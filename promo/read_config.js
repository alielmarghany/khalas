// prints CONFIG (from khalas_promo.html) as JSON, for the python tools
const fs = require('fs'), vm = require('vm'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, 'khalas_promo.html'), 'utf8');
const src = html.match(/const CONFIG = ([\s\S]*?\n});/)[1];
process.stdout.write(JSON.stringify(vm.runInNewContext('(' + src + ')')));
