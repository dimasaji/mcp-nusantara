const { chromium } = require('playwright');
console.log('chromium type:', typeof chromium);
console.log('chromium keys:', Object.keys(chromium).filter(k => k.includes('launch') || k.includes('newPage')));
console.log('chromium.launch:', typeof chromium.launch);

chromium.launch({ headless: true, args: ['--no-sandbox'] }).then(b => {
  console.log('launch result type:', typeof b);
  console.log('launch result newPage:', typeof b.newPage);
  const page = b.newPage();
  console.log('page created:', typeof page);
  b.close();
}).catch(e => console.log('ERROR:', e.message));
