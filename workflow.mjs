import {AgentWorkflowRunner, createOmega, defineWorkflow, inputStep, outputStep, tool, toolStep} from '@future-agi/omega-core'
import {readFileSync, writeFileSync, mkdirSync, existsSync, renameSync, appendFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {spawnSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'

const root=fileURLToPath(new URL('.',import.meta.url))
const digest=bytes=>createHash('sha256').update(bytes).digest('hex')
const python=(step,value)=>{
  const p=spawnSync('python3',['-B','-E','-s',join(root,'batch.py'),step],{
    input:JSON.stringify(value),encoding:'utf8',timeout:15000,env:{PATH:process.env.PATH}})
  if(p.status!==0)throw new Error('Invalid synthetic batch or failed stage: '+step)
  return JSON.parse(p.stdout)
}
function atomic(path,value){
  const tmp=path+'.'+process.pid+'.tmp'
  writeFileSync(tmp,JSON.stringify(value),{mode:0o600,flush:true})
  renameSync(tmp,path)
}
export async function run(batch,base,afterQueue=()=>{},afterCheckpoint=()=>{}){
  // Invalidate pre-guard queues even if the input batch is unchanged.
  const job=digest(JSON.stringify([3,batch]))
  const folder=join(base,job)
  mkdirSync(folder,{recursive:true,mode:0o700})
  const checkpoint=join(folder,'checkpoint.json'), receipt=join(folder,'receipt.json')
  const queue=join(folder,'queue.json')
  const read=path=>JSON.parse(readFileSync(path,'utf8'))
  const audit=line=>appendFileSync(join(folder,'steps.log'),line+'\n',{mode:0o600})
  const verify=()=>{
    const r=read(receipt)
    if(r.job!==job||r.digest!==digest(readFileSync(queue)))throw Error('Queue and receipt disagree')
    return read(queue)
  }
  if(existsSync(receipt))return verify()
  const stage=(name,fn)=>tool({name,description:'RelayLedger '+name,inputSchema:{payload:'string'},
    execute:({payload})=>{audit(name);return {data:JSON.stringify(fn(JSON.parse(payload)))}}})
  const inspect=stage('inspect_reports',x=>python('inspect',x))
  const decide=stage('plan_review',x=>python('plan',x))
  const save=stage('save_queue',x=>{
    if(!Array.isArray(x.queue)||x.queue.length!==batch.length||x.sent!==0)throw Error('Incomplete review')
    if(existsSync(queue)){
      if(JSON.stringify(read(queue))!==JSON.stringify(x))throw Error('Conflicting result')
      audit('reused')
    }else{
      atomic(queue,x);audit('created')
    }
    afterQueue()
    return {job,digest:digest(JSON.stringify(x))}
  })
  const graph=defineWorkflow({name:'RelayLedger',steps:[
    inputStep(),
    toolStep('inspect',inspect,{arguments:{payload:'{{input.source}}'}}),
    toolStep('decide',decide,{arguments:{payload:'{{nodes.inspect.content.data}}'}}),
    toolStep('persist',save,{arguments:{payload:'{{nodes.decide.content.data}}'}}),
    outputStep('result',{inputFrom:'nodes.persist.content.data'})
  ]})
  const app=createOmega({tools:[inspect,decide,save]})
  const runner=new AgentWorkflowRunner({runtime:app.runtime,agents:[],onEvent:async e=>{
    if(e.kind==='workflow.checkpointed'){
      atomic(checkpoint,e.checkpoint)
      afterCheckpoint(e.checkpoint)
    }
  }})
  const input={input:{source:JSON.stringify(batch)}}
  let result
  if(existsSync(checkpoint)){
    const saved=read(checkpoint)
    if(saved.state.input.source!==input.input.source)throw Error('Checkpoint belongs to another batch')
    audit('resume')
    result=await runner.resume(graph.workflow,input,{checkpoint:saved})
  }else result=await runner.run(graph.workflow,input)
  if(!existsSync(queue))throw Error('Workflow did not save a queue: '+result.status+' '+JSON.stringify(result.error))
  if(result.status!=='succeeded')throw Error('Unexpected status: '+result.status+' '+Object.keys(result).join(','))
  atomic(receipt,JSON.parse(result.output))
  return verify()
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
  const useFolder=process.argv[2]==='--folder'
  let raw
  if(useFolder){
    if(!process.argv[3])throw Error('Expected a case folder')
    const p=spawnSync('python3',['-B','-E','-s',join(root,'intake.py'),process.argv[3]],
       {encoding:'utf8',timeout:45000,env:{PATH:process.env.PATH}})
    if(p.status!==0)throw Error('Cannot normalize evidence. Check the input contract.')
    raw=p.stdout
  }else raw=readFileSync(process.argv[2]||'batch.json','utf8')
  if(raw.length>200000)throw Error('Batch too large')
  console.log(JSON.stringify(await run(JSON.parse(raw),process.argv[useFolder?4:3]||'runs'),null,2))
}
