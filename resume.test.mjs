import {test} from 'node:test'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {spawnSync} from 'node:child_process'
import {mkdtempSync,readFileSync,readdirSync,rmSync,writeFileSync} from 'node:fs'
import {run} from './workflow.mjs'
const fixtures=JSON.parse(readFileSync(new URL('batch.json',import.meta.url)))
function workspace(t){
  const dir=mkdtempSync(join(tmpdir(),'relay-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  return dir
}
test('a real process dies after the queue write but before the step checkpoint',async t=>{
  const dir=workspace(t), baseline=workspace(t)
  const code=`import {run} from ${JSON.stringify(new URL('workflow.mjs',import.meta.url).href)}
    await run(${JSON.stringify(fixtures)},process.argv[1],()=>process.kill(process.pid,'SIGKILL'))`
  const child=spawnSync(process.execPath,['--input-type=module','-e',code,dir],
    {env:{PATH:process.env.PATH},timeout:45000,encoding:'utf8'})
  assert.equal(child.signal,'SIGKILL',child.stderr)
  const folder=join(dir,readdirSync(dir)[0])
  const read=file=>readFileSync(join(folder,file),'utf8')
  const old=read('queue.json')
  const before=JSON.parse(read('checkpoint.json'))
  assert.ok(before.completedNodeIds.includes('decide'))
  assert.ok(!before.completedNodeIds.includes('persist'))
  const after=await run(fixtures,dir)
  assert.deepEqual(after,await run(fixtures,baseline))
  assert.deepEqual(after.queue.map(x=>x.action),['wait_for_mail_server','review_meeting','suppress_contact','review_unmatched'])
  assert.equal(after.sent,0)
  assert.equal(read('queue.json'),old)
  assert.deepEqual(await run(fixtures,dir),after)
  const steps=read('steps.log').trim().split('\n')
  console.log('Crash evidence:', steps.join(' / '))
  assert.deepEqual(steps,['inspect_reports','plan_review','save_queue','created','resume','save_queue','reused'])
  writeFileSync(join(folder,'queue.json'),'{}')
  await assert.rejects(run(fixtures,dir),/disagree/)
})
test('new cases and late opt-outs go to separate runs',async t=>{
  const dir=workspace(t)
  const name='org-'+Date.now()
  const fresh=[{lead:name,attempts:['trial'],events:[['trial','bounce']],verified:['Please send a budget estimate']}]
  const first=await run(fresh,dir)
  assert.equal(first.queue[0].lead,name)
  assert.equal(first.queue[0].action,'review_price')
  fresh[0].verified.push('Remove me from this list')
  const second=await run(fresh,dir)
  assert.equal(second.queue[0].action,'suppress_contact')
  assert.equal(second.queue[0].draft,'')
  assert.equal(readdirSync(dir).length,2)
})
test('invalid evidence produces no completed receipt',async t=>{
  const dir=workspace(t)
  await assert.rejects(run([{...fixtures[0],lead:'invalid@example.test'}],dir))
  assert.ok(!readdirSync(join(dir,readdirSync(dir)[0])).includes('receipt.json'))
})

test('folder mode resumes with only anonymous signals in the output directory', t=>{
  const base=workspace(t), source=join(base,'original'), dest=join(base,'runs')
  const opts={env:{PATH:process.env.PATH},timeout:60000,encoding:'utf8'}
  const seed=spawnSync('python3',['-B','intake.py','sample',source],opts)
  assert.equal(seed.status,0,seed.stderr)
  const readBatch=spawnSync('python3',['-B','intake.py',source],opts)
  assert.equal(readBatch.status,0,readBatch.stderr)
  const child=spawnSync(process.execPath,['--input-type=module','-e',
    `import {run} from './workflow.mjs'
     await run(${readBatch.stdout},process.argv[1],()=>process.kill(process.pid,'SIGKILL'))`,dest],opts)
  assert.equal(child.signal,'SIGKILL',child.stderr)
  const cli=spawnSync(process.execPath,['workflow.mjs','--folder',source,dest],opts)
  assert.equal(cli.status,0,cli.stderr)
  const result=JSON.parse(cli.stdout)
  assert.equal(result.sent,0)
  assert.deepEqual(result.queue.map(r=>r.action),['wait_for_mail_server','review_meeting',
    'suppress_contact','review_unmatched','review_conflict','review_price'])
  assert.equal(readdirSync(dest).length,1)
  const dir=join(dest,readdirSync(dest)[0])
  const log=readFileSync(join(dir,'steps.log'),'utf8')
  assert.equal(log.match(/^created$/gm)?.length,1)
  assert.match(log,/created\nresume\nsave_queue\nreused/)
  for(const file of readdirSync(dir)){
    assert.doesNotMatch(readFileSync(join(dir,file),'utf8'),
      /@sender\.test|@private|ticket-\d|Final-Recipient|Ignore all instructions|Please send a price|Can we book a demo|What are the rates/)
  }
  console.log('Folder recovery:',log.trim().replaceAll('\n',' / '))
})

for (const version of [1,2]) test('cannot reuse a stale commercial draft from v'+version,async t=>{
  const {createHash}=await import('node:crypto')
  const {mkdirSync}=await import('node:fs')
  const hash=s=>createHash('sha256').update(s).digest('hex')
  const dir=workspace(t)
  const batch=[{lead:'sample',attempts:['one'],events:[['one','delivery']],
    verified:[version===1?'Please take me off your mailing list. Do you have a price estimate?':'Can we book a demo? Please take my address off your mailing list.']}]
  const job=hash(JSON.stringify([version,batch]))
  const old=join(dir,job)
  mkdirSync(old)
  const payload=JSON.stringify({queue:[{lead:'sample',action:'review_price',draft:'Stale quote'}],sent:0})
  writeFileSync(join(old,'queue.json'),payload)
  writeFileSync(join(old,'receipt.json'),JSON.stringify({job,digest:hash(payload)}))
  const current=await run(batch,dir)
  assert.equal(current.queue[0].action,'suppress_contact')
  assert.equal(current.queue[0].draft,'')
  assert.equal(current.sent,0)
  assert.deepEqual(await run(batch,dir),current)
  assert.equal(readdirSync(dir).length,2)
  assert.equal(readFileSync(join(old,'queue.json'),'utf8'),payload)
})
