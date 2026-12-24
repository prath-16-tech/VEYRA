/**
 * Optional real-browser acceptance using installed Edge and its CDP interface.
 * Requires backend/OCR/MI/frontend services on ports 8000/8001/8002/5173.
 * Creates one synthetic patient and uploads the repository's synthetic OCR image.
 */
import { randomUUID } from 'node:crypto';

const cdpBase = 'http://127.0.0.1:9333';
const patientEmail = `browser-${randomUUID().slice(0, 12)}@veyra.test.com`;
const password = 'SyntheticBrowserAcceptance2026!';
const demoTitle = `Synthetic Demo Persist ${randomUUID().slice(0, 8)}`;
const sample = new URL('../../ocr-engine/sample_documents/rx_clear.png', import.meta.url).pathname.replace(/^\/(.)\:/, '$1:').replaceAll('/', '\\');
const targetResponse = await fetch(`${cdpBase}/json/new?${encodeURIComponent('http://localhost:5173/register?role=PATIENT')}`, { method: 'PUT' });
if (!targetResponse.ok) throw new Error(`Edge CDP target creation failed: ${targetResponse.status}`);
const target = await targetResponse.json();
const socket = new WebSocket(target.webSocketDebuggerUrl);
let nextId = 0;
const pending = new Map();
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
});
await new Promise((resolve, reject) => {
  socket.addEventListener('open', resolve, { once: true });
  socket.addEventListener('error', reject, { once: true });
});

function command(method, params = {}) {
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    pending.set(id, (message) => message.error ? reject(new Error(message.error.message)) : resolve(message.result));
    socket.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const result = await command('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
  return result.result?.value;
}

async function waitFor(expression, timeout = 30000) {
  const until = Date.now() + timeout;
  while (Date.now() < until) {
    const result = await evaluate(expression);
    if (result) return result;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Timed out waiting for browser condition: ${expression}; browser text: ${await evaluate('document.body.innerText.slice(-3500)')}`);
}

await command('Page.enable');
await command('Runtime.enable');
await evaluate("localStorage.setItem('veyra_app_mode','real');sessionStorage.removeItem('veyra_session_v1');location.reload();true");
await waitFor("Boolean(document.querySelector('form input[name=fullName]'))");
await evaluate(`(() => { const values={fullName:'Synthetic Browser Patient',username:'browser.patient',email:${JSON.stringify(patientEmail)},password:${JSON.stringify(password)},dateOfBirth:'1990-01-02',contactNumber:'+910000000002'}; for(const [name,value] of Object.entries(values)){const el=document.querySelector('[name="'+name+'"]');const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;setter.call(el,value);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));} document.querySelector('form').requestSubmit(); return true; })()`);
await waitFor("location.pathname === '/patient/dashboard'", 60000);
await waitFor("document.body.innerText.includes('Welcome back, Synthetic')", 60000);

await command('Page.navigate', { url: 'http://localhost:5173/patient/upload' });
await waitFor("Boolean(document.querySelector('input[type=file]'))", 30000);
await command('DOM.enable');
const { root } = await command('DOM.getDocument', { depth: -1 });
const { nodeId } = await command('DOM.querySelector', { nodeId: root.nodeId, selector: 'input[type=file]' });
if (!nodeId) throw new Error('Upload file input was not rendered.');
await command('DOM.setFileInputFiles', { nodeId, files: [sample] });
await evaluate(`(() => { const button=[...document.querySelectorAll('button')].find((item)=>item.innerText.trim()==='Upload & Extract'); if(!button) throw new Error('Upload button missing'); button.click(); return true; })()`);
await waitFor("document.body.innerText.includes('OCR Verification:')", 90000);
await waitFor("(document.body.innerText.toLowerCase().includes('extracted medications') || document.body.innerText.toLowerCase().includes('extracted labs')) && document.body.innerText.toLowerCase().includes('% confidence')", 180000);
await evaluate(`(async()=>{for(let i=0;i<12;i++){const button=[...document.querySelectorAll('button')].find((candidate)=>{if(candidate.innerText.trim()!=='Confirm')return false;let parent=candidate.parentElement;while(parent&&parent!==document.body){const buttons=[...parent.querySelectorAll('button')].filter((item)=>['Confirm','Edit','Reject'].includes(item.innerText.trim()));const statuses=[...parent.querySelectorAll('span')].map((item)=>item.innerText.trim().toLowerCase());if(buttons.length===3&&statuses.some((status)=>['pending','confirmed','edited','rejected'].includes(status)))return statuses.includes('pending');parent=parent.parentElement;}return false;});if(!button)break;button.click();await new Promise(r=>setTimeout(r,180));}const final=[...document.querySelectorAll('button')].find((b)=>b.innerText.includes('Confirm & Verify Record'));if(final)final.click();return true})()`);
await waitFor("document.body.innerText.includes('Human Verified')", 30000);
await command('Page.navigate', { url: 'http://localhost:5173/patient/summary' });
await waitFor("document.body.innerText.includes('Health Summary') || document.body.innerText.includes('Health summary')", 60000);
await waitFor("!document.body.innerText.includes('Loading your health summary')", 60000);
const realSummaryStatus = await evaluate("document.body.innerText.includes('Unable to load') || document.body.innerText.includes('Medical Intelligence unavailable')");
if (realSummaryStatus) throw new Error('Real patient summary page reported a service error.');

await command('Page.navigate', { url: 'http://localhost:5173/login' });
await waitFor("Boolean(document.querySelector('button'))");
await evaluate("localStorage.setItem('veyra_app_mode','demo');sessionStorage.removeItem('veyra_session_v1');location.reload();true");
await waitFor("[...document.querySelectorAll('button')].some((button)=>button.innerText.includes('Demo Patient'))", 30000);
await evaluate("[...document.querySelectorAll('button')].find((button)=>button.innerText.includes('Demo Patient')).click();true");
await waitFor("location.pathname === '/patient/dashboard'", 30000);
await waitFor("!document.body.innerText.includes('Loading your health overview')", 60000);
if (await evaluate("document.body.innerText.includes('Unable to load dashboard')")) throw new Error('Demo dashboard analysis failed.');
await command('Page.navigate', { url: 'http://localhost:5173/patient/summary' });
await waitFor("document.body.innerText.includes('Health Summary') || document.body.innerText.includes('Health summary')", 60000);
if (await evaluate("document.body.innerText.includes('Demo Medical Intelligence unavailable') || document.body.innerText.includes('Unable to load')")) throw new Error('Demo summary recomputation failed.');
await command('Page.navigate', { url: 'http://localhost:5173/patient/safety' });
await waitFor("document.body.innerText.toLowerCase().includes('safety')", 60000);
if (await evaluate("document.body.innerText.includes('Demo Medical Intelligence unavailable') || document.body.innerText.includes('Unable to load')")) throw new Error('Demo safety recomputation failed.');

await command('Page.navigate', { url: 'http://localhost:5173/login?role=DOCTOR' });
await waitFor("[...document.querySelectorAll('button')].some((button)=>button.innerText.includes('Demo Doctor'))", 30000);
await evaluate("[...document.querySelectorAll('button')].find((button)=>button.innerText.includes('Demo Doctor')).click();true");
await waitFor("location.pathname === '/doctor/dashboard'", 30000);
await waitFor("!document.body.innerText.includes('Loading clinical workspace')", 60000);
if (await evaluate("document.body.innerText.includes('Unable to load doctor dashboard')")) throw new Error('Demo doctor dashboard failed.');

await command('Page.navigate', { url: 'http://localhost:5173/login?role=PATIENT' });
await waitFor("[...document.querySelectorAll('button')].some((button)=>button.innerText.includes('Demo Patient'))", 30000);
await evaluate("[...document.querySelectorAll('button')].find((button)=>button.innerText.includes('Demo Patient')).click();true");
await waitFor("location.pathname === '/patient/dashboard'", 30000);
await command('Page.navigate', { url: 'http://localhost:5173/patient/upload' });
await waitFor("Boolean(document.querySelectorAll('form')[0]?.querySelector('input'))", 30000);
await evaluate(`(() => {const form=document.querySelectorAll('form')[0];const title=form.querySelector('input');const details=form.querySelector('textarea');const set=(el,value)=>{const proto=el instanceof HTMLTextAreaElement?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(el,value);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));};set(title,${JSON.stringify(demoTitle)});set(details,'Synthetic demo patient-reported history entry.');form.requestSubmit();return true})()`);
await command('Page.navigate', { url: 'http://localhost:5173/patient/timeline' });
await waitFor(`document.body.innerText.includes(${JSON.stringify(demoTitle)})`, 30000);
await command('Page.navigate', { url: 'http://localhost:5173/patient/timeline' });
await waitFor(`document.body.innerText.includes(${JSON.stringify(demoTitle)})`, 30000);
await evaluate("localStorage.setItem('veyra_app_mode','real');sessionStorage.removeItem('veyra_session_v1');true");
await command('Page.navigate', { url: 'http://localhost:5173/login?role=PATIENT' });
await waitFor("Boolean(document.querySelector('input[name=email]'))", 30000);
await evaluate(`(() => {const fill=(name,value)=>{const el=document.querySelector('[name="'+name+'"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,value);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));};fill('email',${JSON.stringify(patientEmail)});fill('password',${JSON.stringify(password)});document.querySelector('form').requestSubmit();return true})()`);
await waitFor("location.pathname === '/patient/dashboard'", 30000);
if (await evaluate(`document.body.innerText.includes(${JSON.stringify(demoTitle)})`)) throw new Error('Demo record leaked into real patient mode.');

console.log('PASS: Edge verified real patient registration, genuine PaddleOCR upload, review, verification and Medical Intelligence summary; Demo patient/doctor dashboards, dynamic summary/safety, manual-entry persistence and Demo/Real isolation.');
console.log(`Synthetic patient account created: ${patientEmail}`);
socket.close();
