const { spawnSync } = require('child_process');

const deadlineMs = 120000;
const delayMs = 2000;
const start = Date.now();

function sleep(ms) {
  const sab = new SharedArrayBuffer(4);
  const arr = new Int32Array(sab);
  Atomics.wait(arr, 0, 0, ms);
}

while (true) {
  const result = spawnSync(
    'docker',
    ['exec', 'mongos', 'mongosh', '--port', '27020', '--quiet', '--eval', 'db.adminCommand({ ping: 1 })'],
    { stdio: 'ignore' }
  );

  if (result.status === 0) {
    process.exit(0);
  }

  if (Date.now() - start > deadlineMs) {
    console.error('mongos did not become ready in time');
    process.exit(1);
  }

  sleep(delayMs);
}
