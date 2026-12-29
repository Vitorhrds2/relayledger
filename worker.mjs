import {readFileSync} from 'node:fs'
import {run} from './workflow.mjs'

// Only the rehearsal supplies a fault. A normal invocation ignores the environment.
const [base, fault] = process.argv.slice(2)
const batch = JSON.parse(readFileSync(0, 'utf8'))
function stop(point) {
  if (fault && point === fault) process.kill(process.pid, 'SIGKILL')
}
const result = await run(batch, base, () => stop('write'), checkpoint => {
  stop(checkpoint.completedNodeIds.at(-1))
})
process.stdout.write(JSON.stringify(result))
