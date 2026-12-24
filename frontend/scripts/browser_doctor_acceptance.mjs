/**
 * Browser-to-PostgreSQL doctor acceptance. Reuses a real synthetic patient
 * created by browser_patient_acceptance.mjs, avoiding another OCR inference.
 * Run with the patient email printed by that acceptance script.
 */
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';

const cdpBase = 'http://127.0.0.1:9333';
const frontendBase = 'http://localhost:5173';
const apiPassword = 'SyntheticBrowserAcceptance2026!';
const patientEmail = process.argv[2];
if (!patientEmail || !patientEmail.endsWith('@veyra.test.com')) {
  throw new Error('Pass the synthetic patient email printed by browser_patient_acceptance.mjs.');
}

const suffix = randomUUID().slice(0, 10);
const doctorEmail = `browser-doctor-${suffix}@veyra.test.com`;
const doctorName = `Dr Synthetic Browser Doctor ${suffix}`;
const patientName = 'Synthetic Browser Patient';
const complaint = `Synthetic browser consultation ${suffix}`;
const notes = `Synthetic consented browser note ${suffix}`;
const medicine = `Synthetic Browser Medicine ${suffix}`;
const repoRoot = fileURLToPath(new URL('../../', import.meta.url));
const python = join(repoRoot, 'backend', '.venv', 'Scripts', 'python.exe');
const dbHelper = join(repoRoot, 'backend', 'scripts', 'browser_acceptance_db.py');

const browserInfo = await (await fetch(`${cdpBase}/json/version`)).json();
const browserSocket = new WebSocket(browserInfo.webSocketDebuggerUrl);
let browserCommandId = 0;
const browserPending = new Map();
browserSocket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && browserPending.has(message.id)) {
    browserPending.get(message.id)(message);
    browserPending.delete(message.id);
  }
});
await new Promise((resolve, reject) => {
  browserSocket.addEventListener('open', resolve, { once: true });
  browserSocket.addEventListener('error', reject, { once: true });
});

function browserCommand(method, params = {}) {
  const id = ++browserCommandId;
  return new Promise((resolve, reject) => {
    browserPending.set(id, (message) => message.error ? reject(new Error(message.error.message)) : resolve(message.result));
    browserSocket.send(JSON.stringify({ id, method, params }));
  });
}

async function createIsolatedPage(url) {
  const { browserContextId } = await browserCommand('Target.createBrowserContext', { disposeOnDetach: true });
  const { targetId } = await browserCommand('Target.createTarget', { url, browserContextId });
  let target;
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const pages = await (await fetch(`${cdpBase}/json/list`)).json();
    target = pages.find((page) => page.id === targetId);
    if (target?.webSocketDebuggerUrl) break;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  if (!target?.webSocketDebuggerUrl) throw new Error('Isolated browser page was not created.');
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  let commandId = 0;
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
  const command = (method, params = {}) => {
    const id = ++commandId;
    return new Promise((resolve, reject) => {
      pending.set(id, (message) => message.error ? reject(new Error(message.error.message)) : resolve(message.result));
      socket.send(JSON.stringify({ id, method, params }));
    });
  };
  const evaluate = async (expression) => {
    const result = await command('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
    return result.result?.value;
  };
  const waitFor = async (expression, timeout = 30000) => {
    const until = Date.now() + timeout;
    while (Date.now() < until) {
      if (await evaluate(expression)) return true;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    throw new Error(`Timed out: ${expression}; page text: ${await evaluate('document.body.innerText.slice(-2500)')}`);
  };
  await command('Page.enable');
  await command('Runtime.enable');
  return { socket, browserContextId, command, evaluate, waitFor };
}

function setInput(name, value) {
  const element = document.querySelector(`[name="${name}"]`);
  if (!element) throw new Error(`Missing form field: ${name}`);
  const proto = element instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(element, value);
  element.dispatchEvent(new Event('input', { bubbles: true }));
  element.dispatchEvent(new Event('change', { bubbles: true }));
}

function setSelect(select, optionText) {
  const option = [...select.options].find((item) => item.textContent.includes(optionText));
  if (!option) throw new Error(`Missing select option: ${optionText}`);
  Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(select, option.value);
  select.dispatchEvent(new Event('change', { bubbles: true }));
}

const patient = await createIsolatedPage(`${frontendBase}/login?role=PATIENT`);
const doctor = await createIsolatedPage(`${frontendBase}/register?role=DOCTOR`);
try {
  for (const page of [patient, doctor]) {
    await page.evaluate("localStorage.setItem('veyra_app_mode','real');sessionStorage.clear();location.reload();true");
  }

  await patient.waitFor("Boolean(document.querySelector('input[name=email]'))");
  await patient.evaluate(`(() => {${setInput.toString()}setInput('email',${JSON.stringify(patientEmail)});setInput('password',${JSON.stringify(apiPassword)});document.querySelector('form').requestSubmit();return true})()`);
  await patient.waitFor("location.pathname === '/patient/dashboard'", 60000);

  await doctor.waitFor("Boolean(document.querySelector('input[name=medicalRegistrationNumber]'))");
  await doctor.evaluate(`(() => {${setInput.toString()}const values={fullName:${JSON.stringify(doctorName)},username:${JSON.stringify(`browser.doc.${suffix}`)},email:${JSON.stringify(doctorEmail)},password:${JSON.stringify(apiPassword)},medicalRegistrationNumber:${JSON.stringify(`SYN-${suffix}`)},speciality:'General Medicine',hospitalOrClinic:'Synthetic Browser Clinic'};for(const [name,value] of Object.entries(values))setInput(name,value);document.querySelector('form').requestSubmit();return true})()`);
  await doctor.waitFor("location.pathname === '/doctor/dashboard'", 60000);
  execFileSync(python, [dbHelper, 'verify-doctor', doctorEmail], { cwd: join(repoRoot, 'backend'), encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });

  await patient.command('Page.navigate', { url: `${frontendBase}/patient/settings` });
  await patient.waitFor("document.body.innerText.includes('Grant Doctor Access')");
  await patient.waitFor(`document.body.innerText.includes(${JSON.stringify(doctorName)})`);
  await patient.evaluate(`(() => {const select=[...document.querySelectorAll('select')].find((item)=>[...item.options].some((option)=>option.textContent.includes(${JSON.stringify(doctorName)})));if(!select)throw new Error('Registered doctor is missing from the patient consent directory');${setSelect.toString()}setSelect(select,${JSON.stringify(doctorName)});const grant=[...document.querySelectorAll('button')].find((button)=>button.innerText.trim()==='Grant Consented Access');if(!grant)throw new Error('Grant consent button is missing');grant.click();return true})()`);
  await patient.waitFor(`document.body.innerText.includes(${JSON.stringify(`Access granted to ${doctorName}`)})`);

  await doctor.command('Page.navigate', { url: `${frontendBase}/doctor/patients` });
  await doctor.waitFor("document.body.innerText.includes('My Patients')");
  await doctor.waitFor(`document.body.innerText.includes(${JSON.stringify(patientName)})`);
  await doctor.evaluate(`(() => {const search=document.querySelector('input[placeholder="Search consented patient or condition..."]');if(!search)throw new Error('Doctor patient search is missing');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(search,${JSON.stringify(patientName)});search.dispatchEvent(new Event('input',{bubbles:true}));search.dispatchEvent(new Event('change',{bubbles:true}));return true})()`);
  await doctor.waitFor(`document.body.innerText.includes(${JSON.stringify(patientName)})`);
  const patientRecordsHref = await doctor.evaluate(`(() => {const card=[...document.querySelectorAll('h2')].find((item)=>item.innerText===${JSON.stringify(patientName)})?.closest('div[class*="flex flex-col"]');return [...(card??document).querySelectorAll('a')].find((link)=>link.innerText.includes('View Records'))?.getAttribute('href')??null})()`);
  if (!patientRecordsHref) throw new Error('The doctor UI did not offer the consented patient records action.');
  const patientId = new URL(patientRecordsHref, frontendBase).searchParams.get('patient');
  await doctor.evaluate(`(() => {const link=[...document.querySelectorAll('a')].find((item)=>item.getAttribute('href')===${JSON.stringify(patientRecordsHref)});link.click();return true})()`);
  await doctor.waitFor("location.pathname === '/doctor/records'");
  await doctor.waitFor(`document.body.innerText.includes(${JSON.stringify(patientName)})`);
  if (await doctor.evaluate("document.body.innerText.includes('Pending Human Verification')")) throw new Error('Doctor records view exposed pending OCR data.');

  await doctor.command('Page.navigate', { url: `${frontendBase}/doctor/consultations` });
  await doctor.waitFor("Boolean([...document.querySelectorAll('button')].find((button)=>button.innerText.includes('Save Consultation Note')))");
  await doctor.evaluate(`(() => {const fill=(selector,value)=>{const element=document.querySelector(selector);if(!element)throw new Error('Missing consultation field '+selector);const proto=element instanceof HTMLTextAreaElement?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(element,value);element.dispatchEvent(new Event('input',{bubbles:true}));element.dispatchEvent(new Event('change',{bubbles:true}));};const select=document.querySelector('form select');${setSelect.toString()}setSelect(select,${JSON.stringify(patientName)});fill('input[placeholder="e.g. Follow-up on blood pressure"]',${JSON.stringify(complaint)});fill('textarea[placeholder="Observations, plan, and follow-up guidance..."]',${JSON.stringify(notes)});const button=[...document.querySelectorAll('button')].find((item)=>item.innerText.includes('Save Consultation Note'));button.click();return true})()`);
  await doctor.waitFor(`document.body.innerText.includes(${JSON.stringify(complaint)})`);

  await doctor.command('Page.navigate', { url: `${frontendBase}/doctor/prescriptions` });
  await doctor.waitFor("Boolean([...document.querySelectorAll('button')].find((button)=>button.innerText.includes('Submit Prescription Draft')))");
  await doctor.evaluate(`(() => {${setInput.toString()}${setSelect.toString()}const form=document.querySelector('form');setSelect(form.querySelector('select'),${JSON.stringify(patientName)});const fields={medicine:${JSON.stringify(medicine)},strength:'1 mg',dosage:'1 tablet',frequency:'Once daily',duration:'1 day',instructions:'Synthetic browser acceptance only.'};for(const [name,value] of Object.entries(fields)){const element=form.querySelector('[name="'+name+'"]');const proto=element instanceof HTMLTextAreaElement?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(element,value);element.dispatchEvent(new Event('input',{bubbles:true}));element.dispatchEvent(new Event('change',{bubbles:true}));}form.querySelector('button[type=submit]').click();return true})()`);
  await doctor.waitFor(`document.body.innerText.includes(${JSON.stringify(`Prescription for ${medicine} submitted`)})`);

  execFileSync(python, [dbHelper, 'verify-clinical', patientEmail, doctorEmail, complaint, medicine], { cwd: join(repoRoot, 'backend'), encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });

  await patient.command('Page.navigate', { url: `${frontendBase}/patient/dashboard` });
  await patient.waitFor(`document.body.innerText.includes(${JSON.stringify(complaint)})`, 60000);
  await patient.command('Page.navigate', { url: `${frontendBase}/patient/prescriptions` });
  await patient.waitFor(`document.body.innerText.includes(${JSON.stringify(medicine)})`, 60000);

  await patient.command('Page.navigate', { url: `${frontendBase}/patient/settings` });
  await patient.waitFor(`document.body.innerText.includes(${JSON.stringify(doctorName)})`);
  await patient.evaluate(`(() => {const heading=[...document.querySelectorAll('h3')].find((item)=>item.innerText===${JSON.stringify(doctorName)});if(!heading)throw new Error('Active consent card is missing');const card=heading.closest('div[class*="space-y-3"]')?.parentElement;const revoke=[...(card??document).querySelectorAll('button')].find((button)=>button.innerText.trim()==='Revoke Access');if(!revoke)throw new Error('Patient revoke action is missing');revoke.click();return true})()`);
  await patient.waitFor("document.body.innerText.includes('Revoke Doctor Access?')");
  await patient.evaluate("(() => {const buttons=[...document.querySelectorAll('button')].filter((item)=>item.innerText.trim()==='Revoke Access');if(!buttons.length)throw new Error('Revoke confirmation button is missing');buttons.at(-1).click();return true})()");
  await patient.waitFor("document.body.innerText.includes('REVOKED')");

  await doctor.command('Page.navigate', { url: `${frontendBase}/doctor/records?patient=${patientId}` });
  await doctor.waitFor("document.body.innerText.includes('No consented patient records available.') || document.body.innerText.includes('Access denied')");
  if (await doctor.evaluate(`document.body.innerText.includes(${JSON.stringify(patientName)})`)) throw new Error('Doctor UI still exposes the patient after consent revocation.');

  console.log('PASS: real patient and doctor used isolated browser sessions; patient granted/revoked consent in UI; doctor searched and opened authorized records, created consultation and prescription in UI; patient saw both; PostgreSQL persistence and post-revocation denial verified.');
} finally {
  patient.socket.close();
  doctor.socket.close();
  try { await browserCommand('Target.disposeBrowserContext', { browserContextId: patient.browserContextId }); } catch {}
  try { await browserCommand('Target.disposeBrowserContext', { browserContextId: doctor.browserContextId }); } catch {}
  browserSocket.close();
}
