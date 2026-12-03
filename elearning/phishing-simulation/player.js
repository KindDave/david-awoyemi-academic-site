/* OpenStory player runtime: course engine + LMS adapter (SCORM 1.2 / 2004 / xAPI / cmi5 / local) + DOM renderer.
 *
 * Copyright (c) 2026 Jewoong Moon and OpenStory contributors. MIT License:
 * Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
 * documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
 * rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
 * persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice
 * and this permission notice shall be included in all copies or substantial portions of the Software.
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
 * WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
 * COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
 * OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE. */
(function () {
  'use strict';
  const G = globalThis;

  // ---------- LMS ----------
  // Standard SCORM API discovery: walk parents, then the opener chain (LMS may launch in an iframe or a popup).
  function findApi(win, name) {
    for (let w = win, i = 0; w && i < 500; i++) {
      try { if (w[name]) return w[name]; } catch (e) { /* cross-origin frame */ }
      let next = null;
      try { next = w.parent && w.parent !== w ? w.parent : w.opener; } catch (e) { /* cross-origin */ }
      w = next;
    }
    return null;
  }

  const pad = (n, l = 2) => String(n).padStart(l, '0');
  function timespan(ms, v12) {
    const s = ms / 1000, h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = (s % 60).toFixed(2);
    return v12 ? `${pad(h, 4)}:${pad(m)}:${sec.padStart(5, '0')}` : `PT${h}H${m}M${sec}S`;
  }

  // Interaction responses: SCORM 1.2 uses "," and "."; SCORM 2004 and xAPI use "[,]" and "[.]".
  const ixId = s => String(s).replace(/[^\w.-]/g, '_');
  function fmtResponse(type, r, v12) {
    const sep = v12 ? ',' : '[,]';
    if (type === 'true-false') return v12 ? String(r)[0] : String(r);
    if (type === 'matching') return r.map(p => p.map(ixId).join(v12 ? '.' : '[.]')).join(sep);
    if (Array.isArray(r)) return r.map(ixId).join(sep);
    return v12 ? String(r).slice(0, 255) : String(r);
  }

  // SCORM 1.2 has one lesson_status for both completion and success; the course picks which pair it reports.
  const STATUS12 = { 'passed-incomplete': ['passed', 'incomplete'], 'passed-failed': ['passed', 'failed'], 'completed-incomplete': ['completed', 'incomplete'], 'completed-failed': ['completed', 'failed'] };

  function scormLms(kind, api, opts) {
    const v12 = kind === 'scorm12', mode = v12 && STATUS12[(opts || {}).status12];
    const call = (m12, m04, ...a) => { try { return String(api[v12 ? m12 : m04](...a)); } catch (e) { return ''; } };
    const get = k => call('LMSGetValue', 'GetValue', k);
    const set = (k, v) => call('LMSSetValue', 'SetValue', k, String(v));
    const commit = () => call('LMSCommit', 'Commit', '');
    const t0 = Date.now();
    let ix = 0, status = '', open = false;
    return {
      kind,
      init() {
        open = call('LMSInitialize', 'Initialize', '') === 'true';
        ix = parseInt(get('cmi.interactions._count'), 10) || 0;
        status = get(v12 ? 'cmi.core.lesson_status' : 'cmi.completion_status');
        if (v12 && (status === '' || status === 'not attempted')) set('cmi.core.lesson_status', status = 'incomplete');
        if (!v12 && (status === '' || status === 'unknown' || status === 'not attempted')) set('cmi.completion_status', status = 'incomplete');
        return open;
      },
      resume: () => ({ location: get(v12 ? 'cmi.core.lesson_location' : 'cmi.location'), suspend: get('cmi.suspend_data') }),
      learner: () => get(v12 ? 'cmi.core.student_name' : 'cmi.learner_name').split(',').map(x => x.trim()).filter(Boolean).reverse().join(' '), // the LMS gives "Last, First"
      save(location, suspend) {
        set(v12 ? 'cmi.core.lesson_location' : 'cmi.location', location);
        set('cmi.suspend_data', v12 ? packState(suspend, 4096) : suspend); // 2004 allows 64 000
        commit();
      },
      score(pct) {
        const p = v12 ? 'cmi.core.score.' : 'cmi.score.';
        set(p + 'min', 0); set(p + 'max', 100); set(p + 'raw', pct);
        if (!v12) set('cmi.score.scaled', (pct / 100).toFixed(4));
      },
      result(passed) {
        if (v12) {
          const [ok, bad] = mode || ['passed', 'failed'];
          if (!(mode && !passed && status === ok)) set('cmi.core.lesson_status', status = passed ? ok : bad); // a chosen mode never downgrades a success
        } else { set('cmi.success_status', passed ? 'passed' : 'failed'); set('cmi.completion_status', status = 'completed'); }
        commit();
      },
      complete() {
        if (v12 && !/^(passed|failed|completed)$/.test(status)) set('cmi.core.lesson_status', status = mode ? mode[0] : 'completed');
        if (!v12) set('cmi.completion_status', status = 'completed');
        commit();
      },
      interaction({ id, type = 'choice', response, correct }) {
        const p = `cmi.interactions.${ix++}.`;
        if (v12 && type === 'long-fill-in') type = 'fill-in'; // 1.2 has no long-fill-in
        set(p + 'id', id);
        set(p + 'type', type);
        set(p + (v12 ? 'student_response' : 'learner_response'), fmtResponse(type, response, v12));
        set(p + 'result', correct == null ? 'neutral' : correct ? 'correct' : (v12 ? 'wrong' : 'incorrect'));
        commit();
      },
      finish() {
        if (!open) return;
        open = false;
        set(v12 ? 'cmi.core.session_time' : 'cmi.session_time', timespan(Date.now() - t0, v12));
        set(v12 ? 'cmi.core.exit' : 'cmi.exit', 'suspend');
        commit();
        call('LMSFinish', 'Terminate', '');
      },
    };
  }

  // No LMS (web publish, preview): resume via localStorage, which may be unavailable.
  function localLms(courseId) {
    const key = 'openstory:' + courseId;
    let data = {};
    try { data = JSON.parse(G.localStorage.getItem(key)) || {}; } catch (e) { /* storage blocked */ }
    const put = patch => { Object.assign(data, patch); try { G.localStorage.setItem(key, JSON.stringify(data)); } catch (e) { /* storage blocked */ } };
    return {
      kind: 'local', init: () => true, resume: () => data,
      save: (location, suspend) => put({ location, suspend }),
      score: pct => put({ score: pct }), result: passed => put({ passed }), complete: () => put({ completed: true }),
      interaction() {}, finish() {},
    };
  }

  // xAPI 1.0.3 (Tin Can launch) and cmi5 AU: launch params arrive on the query string and the course talks
  // to the LRS itself. `ready` (token fetch, LaunchData, saved state) must resolve before Engine.start().
  const VERB = 'http://adlnet.gov/expapi/verbs/';
  const CMI5 = { id: 'https://w3id.org/xapi/cmi5/context/categories/cmi5' };
  const MOVEON = { id: 'https://w3id.org/xapi/cmi5/context/categories/moveon' };
  const STATE_ID = 'openstory.resume';
  // cmi5 9.1.0.0-1: the AU assigns every statement a UUID. randomUUID() needs a secure context; LMS content is often plain http.
  const uuid = () => '10000000-1000-4000-8000-100000000000'.replace(/[018]/g, c => (c ^ (G.crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (c / 4)))).toString(16));

  // Legacy Tin Can launchers wrap actor values in arrays: {"name":["A"],"account":[{"accountServiceHomePage":..,"accountName":..}]}.
  function agent(a) {
    const out = { objectType: 'Agent' };
    for (const k in a) out[k] = Array.isArray(a[k]) ? a[k][0] : a[k];
    if (out.account && out.account.accountName) out.account = { homePage: out.account.accountServiceHomePage, name: out.account.accountName };
    return out;
  }

  function xapiLms(kind, win, courseId) {
    const p = new URLSearchParams((win.location && win.location.search) || '');
    let endpoint = p.get('endpoint');
    if (!endpoint) return null;
    if (!endpoint.endsWith('/')) endpoint += '/';
    const cmi5 = kind === 'cmi5';
    const actor = agent(JSON.parse(p.get('actor') || '{}'));
    const activityId = p.get(cmi5 ? 'activityId' : 'activity_id') || 'urn:openstory:' + encodeURIComponent(courseId || 'course');
    const registration = p.get('registration');
    const warn = e => console.warn('OpenStory LRS:', e && e.message ? e.message : e);
    let auth = p.get('auth'), launch = {}, saved = {}, live = false, open = false, ended = false, written = '', pct = null, t0 = Date.now();

    const req = (method, path, body) => win.fetch(endpoint + path, {
      method, keepalive: true, // keepalive: terminated/state must survive pagehide and returnURL navigation
      headers: { Authorization: auth, 'X-Experience-API-Version': '1.0.3', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    }).then(r => { if (!r.ok && r.status !== 404) throw new Error(`${method} ${path.split('?')[0]} ${r.status}`); return r; });
    const stateUrl = id => 'activities/state?' + new URLSearchParams(Object.assign(
      { activityId, agent: JSON.stringify(actor), stateId: id }, registration ? { registration } : {}));
    const getState = id => req('GET', stateUrl(id)).then(r => (r.status === 404 ? {} : r.json()));

    const ready = (cmi5
      ? win.fetch(p.get('fetch'), { method: 'POST' }).then(r => r.json()).then(j => {
        if (!j['auth-token']) throw new Error('cmi5 fetch URL: ' + JSON.stringify(j));
        auth = 'Basic ' + j['auth-token'];
        return getState('LMS.LaunchData');
      }).then(d => { launch = d || {}; })
        // cmi5 11.0.0.0-3: the AU MUST read the learner preferences agent profile before sending statements (404 = none set).
        .then(() => req('GET', 'agents/profile?' + new URLSearchParams({ agent: JSON.stringify(actor), profileId: 'cmi5LearnerPreferences' })))
      : Promise.resolve())
      .then(() => getState(STATE_ID)).then(d => { saved = d || {}; live = true; })
      .catch(warn);

    function stmt(verb, result, cats, object, ext) {
      const context = JSON.parse(JSON.stringify(launch.contextTemplate || {})); // carries the cmi5 session id
      if (registration) context.registration = registration;
      if (cats.length || object) {
        const ca = context.contextActivities = context.contextActivities || {};
        if (cats.length) ca.category = (ca.category || []).concat(cats);
        if (object) ca.parent = [{ id: activityId, objectType: 'Activity' }];
      }
      if (ext) context.extensions = Object.assign(context.extensions || {}, ext);
      const st = { id: uuid(), actor, verb: { id: VERB + verb, display: { 'en-US': verb } }, object: object || { id: activityId, objectType: 'Activity' }, context, timestamp: new Date().toISOString() };
      if (result) st.result = result;
      return st;
    }
    // Statements made in the same moment go in one POST so the LRS stores them in order.
    // Nothing goes to the LRS after terminated (cmi5 8.1.2.0-2: the session token is dead by then).
    const post = sts => !ended && ready.then(() => live && req('POST', 'statements', sts)).catch(warn);
    const send = (...a) => post([stmt(...a)]);
    // State is written with POST (JSON merge): PUT on an existing document needs If-Match on spec-strict LRSs (409).
    // Unchanged state is not re-sent, so the pagehide/exit save never races the terminated statement.
    const putState = () => {
      const body = JSON.stringify(saved);
      if (ended || body === written) return;
      written = body;
      ready.then(() => live && req('POST', stateUrl(STATE_ID), saved)).catch(warn);
    };
    const duration = () => timespan(Date.now() - t0);
    const cmi = moveOn => (cmi5 ? (moveOn ? [CMI5, MOVEON] : [CMI5]) : []);
    const completed = () => stmt('completed', { completion: true, duration: duration() }, cmi(true));
    const judged = () => !cmi5 || (launch.launchMode || 'Normal') === 'Normal'; // Browse/Review: no passed/failed/completed

    return {
      kind, ready,
      get returnURL() { return launch.returnURL; },
      init() { open = true; t0 = Date.now(); send('initialized', null, cmi(false)); return live; },
      resume: () => saved,
      learner: () => actor.name || '',
      save(location, suspend) { Object.assign(saved, { location, suspend }); putState(); },
      // Detailed learning analytics (course.analytics = 'detailed'): time per slide, layers opened, media played/paused/ended.
      // "Allowed" statements in cmi5: no cmi5 category and no cmi5-defined verb (media end is experienced + completion).
      track({ kind, id, name, seconds, position }) {
        const types = { slide: 'http://adlnet.gov/expapi/activities/module', layer: 'http://adlnet.gov/expapi/activities/interaction', media: 'https://w3id.org/xapi/video/activity-type/video' };
        const type = kind === 'slide' || kind === 'layer' ? kind : 'media';
        const object = { id: `${activityId}/${type}/${encodeURIComponent(id)}`, objectType: 'Activity', definition: { type: types[type], name: { 'en-US': String(name || id) } } };
        const at = position != null ? { 'https://w3id.org/xapi/video/extensions/time': Math.round(position * 1000) / 1000 } : null;
        let st;
        if (kind === 'slide') st = stmt('experienced', { duration: timespan(seconds * 1000) }, [], object);
        else if (kind === 'layer') st = stmt('experienced', null, [], object);
        else if (kind === 'ended') st = stmt('experienced', { completion: true, ...(at ? { extensions: at } : {}) }, [], object);
        else {
          st = stmt(kind, at ? { extensions: at } : null, [], object);
          st.verb = { id: 'https://w3id.org/xapi/video/verbs/' + kind, display: { 'en-US': kind } };
        }
        post([st]);
      },
      // Author-defined statement (trigger action). In cmi5 it is an "allowed" statement: no cmi5 category, no cmi5-defined verb.
      statement({ verb, object, response, score, success }) {
        const iri = x => /^[a-z][\w+.-]*:/i.test(x || '');
        const verbId = iri(verb) ? verb : VERB + (verb || 'experienced');
        if (cmi5 && /\/(launched|initialized|completed|passed|failed|abandoned|waived|terminated|satisfied)$/.test(verbId)) return warn('cmi5 reserves verb ' + verbId);
        const result = {};
        if (response) result.response = response;
        if (score != null && !isNaN(score)) result.score = { scaled: Math.max(-1, Math.min(1, score / 100)), raw: score, min: 0, max: 100 };
        if (success != null) result.success = success;
        const st = stmt('experienced', Object.keys(result).length ? result : null, [], {
          id: iri(object) ? object : activityId + '/' + encodeURIComponent(object || 'activity'), objectType: 'Activity',
          definition: { name: { 'en-US': object || 'activity' } } });
        st.verb = { id: verbId, display: { 'en-US': verbId.split('/').pop() } };
        post([st]);
      },
      score(p) { pct = p; },
      result(passed) {
        if (!judged()) return;
        const mastery = cmi5 && launch.masteryScore != null ? +launch.masteryScore : null;
        if (mastery != null && pct != null) passed = pct / 100 >= mastery; // LMS mastery score overrides the course's
        const out = [];
        if (!saved.passed) { // cmi5: one Passed per registration, and no Failed after it
          const result = { success: passed, duration: duration() };
          if (pct != null) result.score = { scaled: pct / 100, raw: pct, min: 0, max: 100 };
          out.push(stmt(passed ? 'passed' : 'failed', result, cmi(true), null, mastery != null ? { 'https://w3id.org/xapi/cmi5/context/extensions/masteryscore': mastery } : null));
          saved.passed = passed;
        }
        if (!saved.completed) { saved.completed = true; out.push(completed()); }
        if (out.length) post(out);
        putState();
      },
      complete() {
        if (!judged() || saved.completed) return;
        saved.completed = true;
        post([completed()]);
        putState();
      },
      interaction({ id, type = 'choice', response, correct }) {
        const result = { response: fmtResponse(type, response, false) };
        if (correct != null) result.success = correct; // surveys (likert, essay) are not judged
        send('answered', result, [], {
          id: activityId + '/interactions/' + encodeURIComponent(id), objectType: 'Activity',
          definition: { type: 'http://adlnet.gov/expapi/activities/cmi.interaction', interactionType: type },
        });
      },
      finish() {
        if (!open) return;
        open = false;
        send('terminated', { duration: duration() }, cmi(false));
        ended = true;
      },
    };
  }

  // AICC HACP (CMI001 v4): the LMS launches with aicc_sid + aicc_url; the course POSTs GetParam / PutParam / ExitAU as forms.
  // The LMS must accept the POST from the course's origin (same origin, or CORS for a plain form POST).
  function aiccLms(win, opts) {
    const p = new URLSearchParams((win.location && win.location.search) || ''), q = k => { for (const [n, v] of p) if (n.toLowerCase() === k) return v; return null; };
    const sid = q('aicc_sid'), url = q('aicc_url');
    if (!sid || !url) return null;
    const mode = STATUS12[(opts || {}).status12], warn = e => console.warn('OpenStory AICC:', e && e.message ? e.message : e), t0 = Date.now();
    const call = (command, data = '') => win.fetch(url, { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ command, version: '4.0', session_id: sid, aicc_data: data }).toString() }).then(r => r.text());
    // HACP response: error=0, then aicc_data=[Core] key=value lines and [Core_Lesson] free text (our suspend data).
    const parse = txt => {
      const out = { core: {}, lesson: '' }, i = txt.search(/aicc_data=/i), data = i < 0 ? '' : txt.slice(i + 10);
      const m = /\[core_lesson\]\r?\n?([\s\S]*)$/i.exec(data);
      if (m) out.lesson = m[1].trim();
      for (const line of (m ? data.slice(0, m.index) : data).split(/\r?\n/)) { const kv = /^\s*([\w.]+)\s*=\s*(.*)$/.exec(line); if (kv) out.core[kv[1].toLowerCase()] = kv[2].trim(); }
      return out;
    };
    const LONG = { p: 'passed', f: 'failed', c: 'completed', i: 'incomplete', b: 'browsed', n: 'not attempted' };
    let core = {}, lesson = '', location = '', status = '', score = null, open = false, timer = null;
    const ready = call('GetParam').then(t => {
      const r = parse(t);
      core = r.core; lesson = r.lesson; location = core.lesson_location || '';
      status = (core.lesson_status || '').split(',')[0].trim().toLowerCase();
      if (LONG[status]) status = LONG[status];
    }).catch(warn);
    const put = exit => {
      const lines = ['[Core]', 'Lesson_Location=' + location, 'Lesson_Status=' + (status || 'incomplete') + (exit ? ',suspend' : ''), 'Time=' + timespan(Date.now() - t0, true)];
      if (score != null) lines.push('Score=' + score);
      return call('PutParam', lines.join('\r\n') + '\r\n[Core_Lesson]\r\n' + lesson).catch(warn);
    };
    const soon = () => { clearTimeout(timer); timer = setTimeout(() => put(false), 400); }; // persist() runs on every click; coalesce
    return {
      kind: 'aicc', ready,
      init() { open = true; if (!status || status === 'not attempted') status = 'incomplete'; return true; },
      resume: () => ({ location, suspend: lesson }),
      learner: () => (core.student_name || '').split(',').map(x => x.trim()).filter(Boolean).reverse().join(' '),
      save(loc, suspend) { location = loc; lesson = packState(suspend, 4096); soon(); },
      score(pct) { score = pct; },
      result(passed) {
        const [ok, bad] = mode || ['passed', 'failed'];
        if (!(mode && !passed && status === ok)) status = passed ? ok : bad;
        clearTimeout(timer); put(false);
      },
      complete() { if (!/^(passed|failed|completed)$/.test(status)) status = mode ? mode[0] : 'completed'; clearTimeout(timer); put(false); },
      interaction() {}, // ponytail: HACP interactions travel in a separate interactions table; not sent yet
      finish() { if (!open) return; open = false; clearTimeout(timer); return put(true).then(() => call('ExitAU')).catch(warn); },
    };
  }

  // LTI 1.3 through OpenStory's tool server (server/lti.js): launched with ?lti_session=, resume and grades go back to it.
  // A course without a quiz reports full marks on completion (completion-only grading).
  function ltiLms(win) {
    const sid = new URLSearchParams((win.location && win.location.search) || '').get('lti_session');
    if (!sid) return null;
    const warn = e => console.warn('OpenStory LTI:', e && e.message ? e.message : e);
    const api = (path, body) => win.fetch('/lti/' + path, { method: body ? 'POST' : 'GET', keepalive: true, headers: { 'Content-Type': 'application/json', 'X-LTI-Session': sid },
      body: body ? JSON.stringify(body) : undefined }).then(r => (r.status === 204 ? null : r.json()));
    let saved = {}, me = {}, pct = null, timer = null, open = false;
    const ready = Promise.all([api('state').then(d => { saved = d || {}; }), api('me').then(d => { me = d || {}; })]).catch(warn);
    const grade = () => api('score', { scoreGiven: pct == null ? 100 : pct, scoreMaximum: 100, completed: true }).catch(warn);
    const flush = () => { clearTimeout(timer); return api('state', saved).catch(warn); };
    return {
      kind: 'lti', ready,
      init() { open = true; return true; },
      resume: () => saved,
      learner: () => me.name || '',
      save(location, suspend) { saved = { location, suspend }; clearTimeout(timer); timer = setTimeout(flush, 400); },
      score(p) { pct = p; },
      result() { flush(); grade(); },
      complete() { if (pct == null) grade(); },
      interaction() {},
      finish() { if (open) { open = false; flush(); } },
      get returnURL() { return me.returnUrl || ''; }, // launch_presentation.return_url; flush() is keepalive, so it outlives the navigation
    };
  }

  function makeLms(kind, win, courseId, opts) {
    if (kind === 'aicc') { const lms = aiccLms(win, opts); if (lms) return lms; }
    if (kind === 'lti') { const lms = ltiLms(win); if (lms) return lms; }
    if (kind === 'scorm12' || kind === 'scorm2004') {
      const api = findApi(win, kind === 'scorm12' ? 'API' : 'API_1484_11');
      if (api) return scormLms(kind, api, opts);
    }
    if (kind === 'xapi' || kind === 'cmi5') {
      const lms = xapiLms(kind, win, courseId);
      if (lms) return lms;
    }
    return localLms(courseId);
  }

  // ---------- Engine (DOM-free) ----------
  const OPS = {
    '==': (a, b) => a == b, '!=': (a, b) => a != b, // eslint-disable-line eqeqeq
    '>': (a, b) => +a > +b, '<': (a, b) => +a < +b, '>=': (a, b) => +a >= +b, '<=': (a, b) => +a <= +b,
  };
  const parseVal = v => (v === 'true' ? true : v === 'false' ? false : v !== '' && !isNaN(v) ? +v : v);
  const norm = s => String(s == null ? '' : s).trim().replace(/\s+/g, ' ').toLowerCase();
  // Question type -> SCORM/xAPI interaction type. Surveys (likert, essay) are recorded but never scored.
  const IX = {
    single: 'choice', multi: 'choice', hotspot: 'choice', truefalse: 'true-false', fillin: 'fill-in', numeric: 'numeric',
    matching: 'matching', dragdrop: 'matching', sequence: 'sequencing', likert: 'likert', essay: 'long-fill-in',
    wordbank: 'matching', seqdrag: 'sequencing', whichword: 'choice', howmany: 'numeric', pickone: 'choice', pickmany: 'choice', shortanswer: 'fill-in',
  };
  // Resume state that must fit a size cap (SCORM 1.2 suspend_data and AICC core_lesson: 4096 characters): over the cap it is
  // LZW-compressed into a base64 alphabet and tagged "LZ1:"; anything without the tag is read as before.
  const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  function lzwPack(str) {
    const bytes = new TextEncoder().encode(str), dict = new Map();
    let next = 256, w = '', out = '';
    const emit = x => { const c = x.length === 1 ? x.charCodeAt(0) : dict.get(x); out += B64[c >> 6] + B64[c & 63]; };
    for (const b of bytes) {
      const ch = String.fromCharCode(b), wc = w + ch;
      if (!w || dict.has(wc)) { w = wc; continue; }
      emit(w);
      if (next < 4096) dict.set(wc, next++); // 12-bit codes; a full dictionary just stops growing
      w = ch;
    }
    if (w) emit(w);
    return out;
  }
  function lzwUnpack(s) {
    const dict = Array.from({ length: 256 }, (_, i) => [i]), out = [];
    let prev = null;
    for (let i = 0; i + 1 < s.length; i += 2) {
      const c = B64.indexOf(s[i]) * 64 + B64.indexOf(s[i + 1]);
      const entry = c < dict.length ? dict[c] : prev && c === dict.length ? prev.concat(prev[0]) : null;
      if (!entry) throw new Error('corrupt resume data');
      for (const b of entry) out.push(b);
      if (prev && dict.length < 4096) dict.push(prev.concat(entry[0]));
      prev = entry;
    }
    return new TextDecoder().decode(new Uint8Array(out));
  }
  const packState = (str, max = 4096) => (String(str).length <= max ? String(str) : 'LZ1:' + lzwPack(String(str)));
  const unpackState = s => (typeof s === 'string' && s.startsWith('LZ1:') ? lzwUnpack(s.slice(4)) : s);

  // End point of an SVG path (absolute and relative commands), for motion paths drawn or typed by hand.
  const PATH_ARGS = { m: 2, l: 2, h: 1, v: 1, c: 6, s: 4, q: 4, t: 2, a: 7, z: 0 };
  function pathEnd(d) {
    let x = 0, y = 0, sx = 0, sy = 0;
    for (const [, cmd, args] of String(d).matchAll(/([MLHVCSQTAZmlhvcsqtaz])([^MLHVCSQTAZmlhvcsqtaz]*)/g)) {
      const k = cmd.toLowerCase(), rel = cmd !== cmd.toUpperCase(), n = (args.match(/-?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi) || []).map(Number), w = PATH_ARGS[k];
      if (k === 'z') { x = sx; y = sy; continue; }
      for (let i = 0; i + w <= n.length; i += w) {
        const g = n.slice(i, i + w);
        if (k === 'h') x = (rel ? x : 0) + g[0];
        else if (k === 'v') y = (rel ? y : 0) + g[0];
        else { x = (rel ? x : 0) + g[w - 2]; y = (rel ? y : 0) + g[w - 1]; }
        if (k === 'm' && i === 0) { sx = x; sy = y; }
      }
    }
    return { x, y };
  }

  const SURVEY = { likert: 1, essay: 1, pickone: 1, pickmany: 1, shortanswer: 1 };
  const DD = { dragdrop: 1, wordbank: 1, seqdrag: 1 }; // drag items onto targets (word bank: words into blanks; sequence: items into numbered slots)
  const MULTI = { multi: 1, pickmany: 1 };

  class Engine {
    constructor(course, lms, view) {
      this.c = course; this.lms = lms; this.view = view || {};
      this.vars = Object.assign({}, course.variables);
      this.answers = {}; this.visited = {}; this.draws = {}; this.memo = {};
      this.slide = null; this.layers = []; this.state = {}; this.hidden = {}; this.pos = {}; this.placed = {};
      this.t = 0; this.playing = false; this.ended = false; this.review = false; this.mediaLen = 0;
      this.slides = course.slides;
    }

    // course.resume: 'always' (default) picks up where the learner left off, 'never' starts fresh, 'ask' lets the view prompt.
    start() {
      this.lms.init();
      const r = this.lms.resume() || {}, mode = this.c.resume || 'always';
      let s = null;
      try { s = JSON.parse(unpackState(r.suspend)); } catch (e) { /* fresh attempt */ }
      const go = yes => {
        if (yes && s) { Object.assign(this.vars, s.v); this.answers = s.a || {}; this.visited = s.s || {}; this.draws = s.d || {}; this.quizStart = s.q == null ? null : s.q; }
        this.slides = this.expand();
        this.goto(yes && this.find(r.location) ? r.location : this.slides[0].id);
      };
      const saved = !!(s || r.location);
      if (saved && mode === 'ask' && this.view.askResume) this.view.askResume(go);
      else go(saved && mode !== 'never');
    }

    // Replace "draw from bank" placeholder slides with randomly drawn bank slides; the draw is saved so resume sees the same questions.
    expand() {
      const out = [], used = new Set(); // a bank slide appears at most once, even across several draw slides
      for (const s of this.c.slides) if (s.draw && this.draws[s.id]) this.draws[s.id].forEach(id => used.add(id));
      for (const s of this.c.slides) {
        if (!s.draw) { out.push(s); continue; }
        const bank = (this.c.banks || []).find(b => b.id === s.draw.bank);
        if (!bank || !(bank.slides || []).length) continue;
        let ids = this.draws[s.id];
        if (!ids) {
          ids = bank.slides.map(x => x.id).filter(id => !used.has(id));
          for (let i = ids.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [ids[i], ids[j]] = [ids[j], ids[i]]; }
          ids = this.draws[s.id] = ids.slice(0, +s.draw.count || ids.length);
          ids.forEach(id => used.add(id));
        }
        for (const id of ids) { const b = bank.slides.find(x => x.id === id); if (b) out.push(b); }
      }
      return out.length ? out : this.c.slides.filter(s => !s.draw);
    }

    find(id) { return this.slides.find(s => s.id === id); }
    layer(id) { return (this.slide.layers || []).find(l => l.id === id); }
    index() { return this.slides.indexOf(this.slide); }
    objects(slide = this.slide) { return [].concat(slide.objects || [], ...(slide.layers || []).map(l => l.objects || [])); }
    obj(id) { return this.objects().find(o => o.id === id); }
    posOf(o) { return this.pos[o.id] || { x: o.x, y: o.y }; }
    text(s) { return String(s == null ? '' : s).replace(/%(\w+)%/g, (m, k) => { const x = this.v(k); return x === undefined ? m : x; }); }
    api() { return { GetVar: k => this.v(k), SetVar: (k, v) => this.setVar(k, v), goto: id => this.goto(id) }; }

    // Variable lookup; read-only built-ins are computed on read (never saved) and lose to a course variable of the same name.
    v(k) {
      if (k in this.vars) return this.vars[k];
      const n = this.slides.length, lang = this.c.lang || undefined;
      switch (k) {
        case 'SlideNumber': return this.index() + 1;
        case 'SlideCount': return n;
        case 'ProgressPercent': return n ? Math.round((this.slides.filter(s => this.visited[s.id]).length / n) * 100) : 0;
        case 'Date': return new Date().toLocaleDateString(lang);
        case 'Time': return new Date().toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit' });
        case 'Scene': return (this.slide && this.slide.scene) || '';
        case 'PlayerVolume': case 'CaptionsOn': case 'PlaybackSpeed': { const p = this.view.playerState ? this.view.playerState() : { volume: 1, captions: false, speed: 1 }; return { PlayerVolume: p.volume, CaptionsOn: p.captions, PlaybackSpeed: p.speed }[k]; }
        case 'LearnerName': return (this.lms.learner && this.lms.learner()) || '';
        case 'CourseTitle': return this.c.title || '';
        default: return undefined;
      }
    }

    // Lightbox: the slide opens as a modal over the current one, whose whole state is kept in this.lb until it closes.
    // Jumping anywhere from inside a lightbox closes it first (next/prev are relative to the base slide).
    lightbox(id) {
      if (!this.lb && this.find(id)) this.goto(id, true);
    }
    closeLightbox() {
      const b = this.lb;
      if (!b) return;
      this.lb = null;
      Object.assign(this, b);
      this.seen = Object.assign({}, this.state); this.touching = {}; this.hits(true);
      this.persist();
      if (this.view.slide) this.view.slide();
      this.update();
    }

    goto(target, lightbox) {
      const KEEP = ['slide', 'layers', 'state', 'hidden', 'pos', 't', 'playing', 'placed', 'locked', 'tries', 'ended', 'mediaLen', 'pausedBy'];
      if (this.lb && !lightbox) { Object.assign(this, this.lb); this.lb = null; }
      const i = this.index();
      let slide;
      if (target === 'next') slide = this.review ? this.slides.slice(i + 1).find(s => s.question && this.answers[s.id]) || this.find(this.reviewReturn) : this.slides[i + 1];
      else if (target === 'prev') slide = this.slides[i - 1];
      else slide = this.find(target);
      if (!slide) return;
      if (this.review && !slide.question) this.review = false;
      if (lightbox) this.lb = Object.fromEntries(KEEP.map(k => [k, this[k]]));
      else if (this.slide && this.slide.revisit === 'resume') this.memo[this.slide.id] = { state: this.state, hidden: this.hidden, layers: this.layers, t: this.t, pos: this.pos };
      const m = slide.revisit === 'resume' && this.memo[slide.id];
      this.leaveSlide();
      this.slideAt = Date.now();
      this.slide = slide; this.locked = false; this.tries = 0; this.placed = {}; this.mediaLen = 0; this.ended = false; this.pausedBy = null; this.maxT = 0;
      if (m) Object.assign(this, { state: m.state, hidden: m.hidden, layers: m.layers, t: m.t, pos: m.pos });
      else {
        this.layers = []; this.state = {}; this.hidden = {}; this.pos = {}; this.t = 0;
        for (const o of this.objects()) { this.state[o.id] = o.initialState || 'normal'; this.hidden[o.id] = !!o.hidden; }
        this.shuffle();
      }
      this.playing = true;
      this.seen = Object.assign({}, this.state); this.touching = {}; this.hits(true);
      this.visited[slide.id] = 1;
      this.log('slide', null, { title: slide.title || slide.id });
      if (this.c.timeLimit && slide.question && this.quizStart == null && !this.review) this.quizStart = this.now(); // the clock starts at the first question
      if (this.review && slide.question) this.restoreAnswer();
      this.persist();
      if (this.view.slide) this.view.slide();
      const mode = this.c.completion || 'lastSlide';
      if (mode === 'lastSlide' && this.index() === this.slides.length - 1) this.lms.complete();
      if (mode === 'slidesViewed' && Object.keys(this.visited).length >= (+this.c.minSlides || this.slides.length)) this.lms.complete();
      if (this.review && slide.question) { const a = this.answers[slide.id]; this.showLayer(a && a.ok === false ? slide.question.incorrectLayer : slide.question.correctLayer); }
      else this.fire('slideStart');
    }

    shuffle() {
      const q = this.slide.question;
      if (!q || !q.shuffle) return;
      const ids = q.choices || [], spots = ids.map(id => { const o = this.obj(id); return o && { x: o.x, y: o.y }; });
      for (let i = spots.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [spots[i], spots[j]] = [spots[j], spots[i]]; }
      ids.forEach((id, i) => { if (spots[i]) this.pos[id] = spots[i]; });
    }

    restoreAnswer() {
      const q = this.slide.question, a = this.answers[this.slide.id];
      this.locked = true;
      if (!a) return;
      if (DD[q.type]) for (const [d, t] of a.r) this.place(d, t);
      else if (Array.isArray(a.r)) for (const id of q.choices || []) this.state[id] = a.r.includes(id) ? 'selected' : 'disabled';
    }

    // ----- timeline -----
    duration() {
      const s = this.slide;
      if (+s.duration > 0) return +s.duration;
      let d = this.mediaLen;
      for (const o of this.objects()) d = Math.max(d, +o.start || 0, +o.end || 0);
      for (const c of s.cues || []) d = Math.max(d, +c.t || 0);
      return d;
    }
    visible(o) {
      return !this.hidden[o.id] && this.t >= (+o.start || 0) && (o.end == null || o.end === '' || this.t < +o.end);
    }
    advance(dt) {
      if (!this.playing || !this.slide) return;
      const slide = this.slide, from = this.t, D = this.duration();
      this.t = D > 0 ? Math.min(from + dt, D) : from + dt;
      this.maxT = Math.max(this.maxT || 0, this.t); // how far the learner has watched (course.seek 'viewed')
      for (const c of slide.cues || []) {
        if (+c.t > from && +c.t <= this.t) { this.fire('cue', c.id); if (this.slide !== slide) return; }
      }
      if (D > 0 && this.t >= D && !this.ended) { this.ended = true; this.playing = false; (this.seenEnd = this.seenEnd || {})[slide.id] = 1; this.fire('timelineEnd'); }
    }
    seek(t) {
      const D = this.duration(), cap = this.c.seek === 'viewed' && !(this.seenEnd || {})[this.slide.id] ? Math.max(this.maxT || 0, this.t) : Infinity; // no skipping ahead of what was watched
      this.t = Math.max(0, Math.min(+t, D || +t, cap));
      this.ended = D > 0 && this.t >= D;
    }
    play() { if (this.ended) this.seek(0); this.playing = true; }
    pause() { this.playing = false; }
    mediaLength(ms) { this.mediaLen = Math.max(this.mediaLen, ms); }

    // ----- triggers -----
    ok(t) {
      const cs = t.conditions || [];
      const test = c => (OPS[c.op] || OPS['=='])(c.var != null ? this.v(c.var) : this.state[c.obj], parseVal(this.text(c.value)));
      if (!cs.length) return true;
      if (cs.some(c => c.join)) { // mixed: c.join 'and' | 'or' before each condition; AND binds tighter than OR
        let any = false, all = true;
        cs.forEach((c, i) => { if (i && c.join === 'or') { any = any || all; all = true; } all = all && test(c); });
        return any || all;
      }
      return t.any ? cs.some(test) : cs.every(test);
    }

    scopes() { return [this.slide, ...this.layers.map(id => this.layer(id))]; }
    fire(event, source, scopes, match) {
      const slide = this.slide;
      scopes = scopes || this.scopes();
      for (const scope of scopes) {
        for (const t of (scope && scope.triggers) || []) {
          if (this.slide !== slide) return; // a trigger jumped away
          if (t.event !== event || (t.source || null) !== (source == null ? null : String(source)) || (match && !match(t))) continue;
          if (t.disabled) { this.log('skip', t); continue; }
          if (this.ok(t)) { this.log('run', t); this.run(t); }
          else if (t.else && t.else.action) { this.log('else', t); this.run(t.else); } // "Else": the alternative action when the conditions fail
          else this.log('false', t);
        }
      }
    }

    interactive(o) {
      if (!o || this.state[o.id] === 'disabled' || !this.visible(o)) return false;
      const inLayer = (this.slide.layers || []).find(l => (l.objects || []).includes(o));
      if (inLayer) return this.layers.includes(inLayer.id);
      return !this.layers.some(id => { const l = this.layer(id); return l && l.preventBaseClick; });
    }

    click(id) {
      const o = this.obj(id);
      if (!this.interactive(o)) return;
      const q = this.slide.question;
      if (q && !DD[q.type] && (q.choices || []).includes(id)) {
        if (this.locked) return;
        const multi = !!MULTI[q.type], on = this.state[id] !== 'selected';
        if (!multi) for (const c of q.choices) this.state[c] = 'normal';
        this.state[id] = on || !multi ? 'selected' : 'normal';
      } else if (o.group) {
        for (const x of this.objects()) if (x.group === o.group) this.state[x.id] = 'normal';
        this.state[id] = 'selected';
      } else if (o.states && o.states.visited) this.state[id] = 'visited';
      this.stateEvents();
      this.fire('click', id);
      this.update();
    }
    // A 360° image hotspot (or any non-object click source) fires its click triggers.
    hotspot(id) { this.fire('click', id); this.update(); }

    // "State changes" triggers: diff against the last seen states (t.state narrows to one target state).
    stateEvents() {
      const prev = this.seen || {};
      this.seen = Object.assign({}, this.state);
      for (const id in this.state) if (id in prev && prev[id] !== this.state[id]) this.fire('stateChange', id, null, t => !t.state || t.state === this.state[id]);
    }
    // "Object intersects / stops intersecting" triggers: { event: 'intersect'|'intersectEnd', source, with }.
    hits(silent) {
      if (!this.slide) return;
      const box = o => { const p = this.posOf(o); return { x: p.x, y: p.y, r: p.x + o.w, b: p.y + o.h }; };
      for (const scope of this.scopes()) for (const t of (scope && scope.triggers) || []) {
        if (t.event !== 'intersect' && t.event !== 'intersectEnd') continue;
        const a = this.obj(t.source), b = this.obj(t.with), key = t.source + '|' + t.with;
        if (!a || !b || key in (this.hitsDone || {})) continue;
        (this.hitsDone = this.hitsDone || {})[key] = 1;
        const p = box(a), q = box(b), on = this.visible(a) && this.visible(b) && p.x < q.r && q.x < p.r && p.y < q.b && q.y < p.b;
        if (on === !!this.touching[key]) continue;
        this.touching[key] = on;
        if (!silent) this.fire(on ? 'intersect' : 'intersectEnd', a.id, null, x => x.with === b.id);
      }
      this.hitsDone = null;
    }
    // Free dragging (o.draggable outside a drag-and-drop question): live position for intersect triggers, then drop.
    probe(id, x, y) { this.pos[id] = { x, y }; this.hits(); }
    moveTo(id, x, y) {
      if (!this.interactive(this.obj(id))) return;
      this.pos[id] = { x, y };
      this.hits();
      this.fire('drop', id);
      this.update();
    }
    hover(id) { if (this.interactive(this.obj(id))) this.fire('hover', id); }
    key(k) { this.fire('key', k); }
    mediaEnd(id) { this.fire('mediaEnd', id); }
    // More gestures: double-click, right-click, an input losing focus.
    dblclick(id) { if (this.interactive(this.obj(id))) { this.fire('dblclick', id); this.update(); } }
    rclick(id) { if (this.interactive(this.obj(id))) { this.fire('rightClick', id); this.update(); } }
    blurred(id) { this.fire('focusLost', id); this.update(); }
    hasTrigger(event) { return this.scopes().some(sc => sc && (sc.triggers || []).some(t => t.event === event && !t.disabled)); }
    // The player's Prev/Next buttons: slide triggers "user clicks Next/Prev" replace the default jump (as in Storyline).
    nav(dir) {
      const ev = dir === 'next' ? 'navNext' : 'navPrev';
      if (this.hasTrigger(ev)) { this.fire(ev); this.update(); } else this.goto(dir);
    }
    // Swipe on touch screens: swipe triggers if the slide has them, otherwise next/previous slide (course.swipe: false turns it off).
    swipe(dir) {
      const ev = dir === 'left' ? 'swipeLeft' : 'swipeRight';
      if (this.hasTrigger(ev)) { this.fire(ev); this.update(); } else if (this.c.swipe !== false) this.nav(dir === 'left' ? 'next' : 'prev');
    }
    // Answered questions for "Print results": title, the learner's answer, right/wrong.
    results() {
      const label = (s, id) => { const o = this.objects(s).find(x => x.id === id); return o ? o.text || o.alt || id : id; };
      return this.slides.filter(s => s.question && this.answers[s.id]).map(s => {
        const a = this.answers[s.id], r = Array.isArray(a.r) ? a.r.map(x => (Array.isArray(x) ? x.map(y => label(s, y)).join(' → ') : label(s, x))).join(', ') : String(a.r);
        return { title: s.title || s.id, answer: r, ok: a.ok };
      });
    }

    // Debugger feed (preview only): set `engine.trace = entry => …` to receive every trigger decision, variable change and jump.
    log(kind, t, extra) { if (this.trace) this.trace({ kind, t, slide: this.slide && this.slide.id, at: this.t, ...extra }); }
    // Learning analytics hook (xAPI/cmi5 only, opt-in per course): kind slide | layer | played | paused | ended.
    track(kind, id, name, extra) { if (this.c.analytics === 'detailed' && this.lms.track) this.lms.track({ kind, id, name, ...extra }); }
    leaveSlide() {
      if (this.slide && this.slideAt != null) this.track('slide', this.slide.id, this.slide.title, { seconds: (Date.now() - this.slideAt) / 1000 });
      this.slideAt = null;
    }

    setVar(name, val) {
      const old = this.vars[name];
      if (old !== val) this.log('var', null, { name, old, val });
      this.vars[name] = val;
      if (old !== val) this.fire('varChange', name);
      this.persist();
      this.update();
    }

    // Drag-and-drop: center the item on its target (or send it home when dropped on nothing).
    // Options on the question: q.onePerTarget sends an item already on that target home; q.dropStates shows right/wrong
    // right away (states dropCorrect / dropIncorrect when the item has them, else selected).
    place(dragId, targetId) {
      const d = this.obj(dragId), t = targetId && this.obj(targetId), q = (this.slide && this.slide.question) || {};
      if (!t) { delete this.placed[dragId]; delete this.pos[dragId]; if (q.dropStates) this.state[dragId] = 'normal'; return; }
      if (q.onePerTarget) for (const [other, at] of Object.entries(this.placed)) if (at === targetId && other !== dragId) { delete this.placed[other]; delete this.pos[other]; if (q.dropStates) this.state[other] = 'normal'; }
      this.placed[dragId] = targetId;
      this.pos[dragId] = { x: t.x + (t.w - d.w) / 2, y: t.y + (t.h - d.h) / 2 };
      if (q.dropStates && !q.delayStates) {
        const right = (q.pairs || {})[dragId] === targetId, st = right ? 'dropCorrect' : 'dropIncorrect';
        this.state[dragId] = d.states && d.states[st] ? st : 'selected';
      }
    }
    drop(dragId, targetId) {
      if (this.locked || !this.interactive(this.obj(dragId))) return;
      this.place(dragId, targetId);
      const q = this.slide.question;
      if (targetId && q && q.returnWrong && (q.pairs || {})[dragId] !== targetId) this.place(dragId, null); // wrong target: back to the start
      this.hits();
      this.fire('drop', dragId);
      this.update();
    }

    run(t) {
      const v = t.value;
      switch (t.action) {
        case 'jumpTo': return this.goto(t.target);
        case 'showLayer': return this.showLayer(t.target);
        case 'hideLayer': this.hideLayer(t.target); break;
        case 'setVar': { // value may name other variables: "%Score%", "%a% points"
          const cur = this.v(t.target), val = parseVal(this.text(v)), a = +cur || 0, b = +val || 0;
          const round = x => Math.round(x * 1e9) / 1e9; // 0.1 + 0.2 shows as 0.3
          const ops = { add: round(a + b), sub: round(a - b), mul: round(a * b), div: b ? round(a / b) : a, toggle: !cur }; // ÷ 0 keeps the value
          return this.setVar(t.target, t.op in ops ? ops[t.op] : val);
        }
        case 'setState': this.state[t.target] = v || 'normal'; break;
        case 'show': this.hidden[t.target] = false; break;
        case 'hide': this.hidden[t.target] = true; break;
        case 'motion': {
          const o = this.obj(t.target);
          if (!o) return;
          const p = this.posOf(o);
          if (t.path) { // drawn path (SVG, relative to where the object is now): it ends where the path ends
            const end = pathEnd(t.path);
            this.pos[o.id] = { x: p.x + end.x, y: p.y + end.y, dur: +t.dur || 1000, path: String(t.path), orient: !!t.orient, seq: (this.motionSeq = (this.motionSeq || 0) + 1) };
            break;
          }
          const [dx, dy] = String(v || '0,0').split(',').map(Number);
          this.pos[o.id] = { x: p.x + (dx || 0), y: p.y + (dy || 0), dur: +t.dur || 1000 };
          break;
        }
        case 'play': case 'pause': case 'stopMedia': if (this.view.media) this.view.media(t.target, t.action === 'stopMedia' ? 'stop' : t.action); return;
        case 'jumpScene': { const s = this.slides.find(x => x.scene === t.target); return s ? this.goto(s.id) : undefined; }
        case 'email': if (this.view.open) this.view.open('mailto:' + this.text(v || t.target).replace(/^mailto:/i, '')); return;
        case 'openFile': if (this.view.open) this.view.open(this.text(t.target || v)); return;
        case 'playerSet': if (this.view.playerSet) this.view.playerSet(t.target, this.text(v)); return; // volume 0–1, captions on/off/toggle, speed
        case 'printResults': if (this.view.printResults) this.view.printResults(this.results()); return;
        case 'emphasis': if (this.view.emphasis) this.view.emphasis(t.target, v || 'pulse', +t.dur || 700); return;
        case 'pauseTimeline': this.pause(); break;
        case 'resumeTimeline': this.play(); break;
        case 'submitQuestion': this.submitQuestion(); break;
        case 'submitResults': this.submitResults(); break;
        case 'resetQuiz': return this.resetQuiz(t);
        case 'reviewQuiz': return this.reviewQuiz();
        case 'complete': this.lms.complete(); break;
        case 'openUrl': if (this.view.open) this.view.open(v || t.target); break;
        // GetPlayer() as well as player: scripts written for Storyline keep working.
        case 'js': try { const api = this.api(); new Function('player', 'GetPlayer', String(v || ''))(api, () => api); } catch (e) { console.warn('OpenStory JS trigger:', e); } break; // eslint-disable-line no-new-func
        case 'exit': this.leaveSlide(); this.persist(); this.lms.finish(); if (this.view.exit) this.view.exit(); return;
        case 'lightbox': return this.lightbox(t.target);
        case 'closeLightbox': return this.closeLightbox();
        case 'xapi': // custom statement; cmi5 "allowed" statement, no-op without an LRS
          if (this.lms.statement) this.lms.statement({ verb: this.text(t.verb), object: this.text(t.target), response: v == null ? '' : this.text(v),
            score: t.score === '' || t.score == null ? null : +this.text(t.score), success: t.success == null || t.success === '' ? null : String(t.success) === 'true' });
          return;
        case 'certificate': if (this.view.certificate) this.view.certificate(this.certificate()); return;
        default: return;
      }
      this.stateEvents();
      this.hits();
      this.persist();
      this.update();
    }

    showLayer(id) {
      const l = id && this.layer(id);
      if (!l) return;
      this.layers = l.hideOthers === false ? this.layers.filter(x => x !== id).concat(id) : [id];
      if (l.pauseBase) { this.pausedBy = id; this.playing = false; }
      this.track('layer', id, l.title);
      this.update();
      this.fire('layerStart', null, [l]);
    }
    hideLayer(id) {
      this.layers = id ? this.layers.filter(l => l !== id) : [];
      if (this.pausedBy && !this.layers.includes(this.pausedBy)) { this.pausedBy = null; this.playing = !this.ended; }
    }

    // ----- quiz -----
    inputVal(id) { const o = this.obj(id); return o ? this.vars[o.var || o.id] : undefined; }

    answer(q) {
      switch (q.type) {
        case 'fillin': case 'numeric': case 'essay': case 'howmany': case 'shortanswer': {
          const v = String(this.inputVal(q.input) == null ? '' : this.inputVal(q.input)).trim();
          if (!v) return null;
          if (SURVEY[q.type]) return { r: v, ok: null };
          if (q.type === 'numeric' || q.type === 'howmany') { const n = +v; return { r: v, ok: v !== '' && !isNaN(n) && n >= +q.min && n <= +q.max }; }
          const same = a => (q.caseSensitive ? String(a).trim() === v : norm(a) === norm(v));
          return { r: v, ok: (q.accept || []).some(same) };
        }
        case 'matching': case 'sequence': {
          const sels = q.selects || [], vals = sels.map(id => String(this.inputVal(id) == null ? '' : this.inputVal(id)));
          if (!sels.length || vals.some(x => !x)) return null;
          const right = sels.filter((id, i) => vals[i] === String(this.obj(id).answer)).length, ok = right === sels.length, frac = right / sels.length;
          if (q.type === 'sequence') return { r: sels.map((id, i) => [id, +vals[i]]).sort((a, b) => a[1] - b[1]).map(x => x[0]), ok, frac };
          return { r: sels.map((id, i) => [id, vals[i]]), ok, frac };
        }
        case 'dragdrop': case 'wordbank': case 'seqdrag': {
          if (!Object.keys(this.placed).length) return null;
          const pairs = q.pairs || {};
          const items = q.choices || [], right = items.filter(d => (this.placed[d] || null) === (pairs[d] || null)).length;
          return { r: Object.entries(this.placed), ok: right === items.length, frac: items.length ? right / items.length : 0 };
        }
        default: {
          const picked = (q.choices || []).filter(id => this.state[id] === 'selected');
          if (!picked.length) return null;
          if (SURVEY[q.type]) return { r: picked, ok: null };
          const correct = q.correct || [];
          const hit = picked.filter(id => correct.includes(id)).length, miss = picked.length - hit; // partial credit: right picks minus wrong picks
          return { r: picked, ok: hit === correct.length && !miss, frac: correct.length ? Math.max(0, (hit - miss) / correct.length) : 0 };
        }
      }
    }

    submitQuestion() {
      const s = this.slide, q = s.question;
      if (!q || this.locked) return;
      const a = this.answer(q);
      if (!a) return;
      this.tries = (this.tries || 0) + 1;
      if (a.ok === false && this.tries < (+q.attempts || 1)) { this.showLayer(q.tryAgainLayer || q.incorrectLayer); return; }
      this.answers[s.id] = a.frac == null || a.ok ? { ok: a.ok, r: a.r } : { ok: a.ok, r: a.r, frac: a.frac };
      this.locked = true;
      const response = q.type === 'truefalse' ? (a.r[0] === (q.choices || [])[0] ? 'true' : 'false') : a.r;
      this.lms.interaction({ id: s.id, type: IX[q.type] || 'choice', response, correct: a.ok });
      if (DD[q.type] && q.dropStates && q.delayStates) for (const [d, t] of Object.entries(this.placed)) { const o = this.obj(d), st = (q.pairs || {})[d] === t ? 'dropCorrect' : 'dropIncorrect'; this.state[d] = o && o.states && o.states[st] ? st : 'selected'; }
      if (!DD[q.type]) for (const id of q.choices || []) if (this.state[id] !== 'selected') this.state[id] = 'disabled';
      const perChoice = q.feedback && Array.isArray(a.r) && a.r.length === 1 && q.feedback[a.r[0]];
      this.persist();
      this.update();
      this.showLayer(perChoice || (a.ok === false ? q.incorrectLayer : q.correctLayer));
    }

    // A quiz block on a page slide: graded and reported like a question slide (interaction id "<slide>.<block>").
    answerBlock(blockId, picked) {
      const s = this.slide, b = ((s.page && s.page.blocks) || []).find(x => x.id === blockId);
      if (!b || this.answers[s.id + '.' + b.id]) return null;
      const correct = (b.question && b.question.correct) || [], ok = picked.length === correct.length && picked.every(id => correct.includes(id));
      this.answers[s.id + '.' + b.id] = { ok, r: picked };
      this.lms.interaction({ id: s.id + '.' + b.id, type: 'choice', response: picked, correct: ok });
      this.persist();
      return ok;
    }

    submitResults() {
      let total = 0, got = 0;
      for (const s of this.slides) {
        const q = s.question;
        if (!q || SURVEY[q.type]) continue;
        const pts = q.points == null || q.points === '' ? 10 : +q.points;
        total += pts;
        const a = this.answers[s.id];
        if (a) got += a.ok ? pts : q.partial ? pts * (a.frac || 0) : 0; // q.partial: multi-select, matching, sequence, drag and drop
      }
      for (const s of this.slides) for (const b of (s.page && s.page.blocks) || []) { // knowledge checks on block pages
        if (b.type !== 'quiz' || (b.question || {}).points === 0) continue;
        const pts = b.question.points == null || b.question.points === '' ? 10 : +b.question.points, a = this.answers[s.id + '.' + b.id];
        total += pts;
        if (a && a.ok) got += pts;
      }
      const pct = total ? Math.round((got / total) * 100) : 0;
      const passed = pct >= (this.c.passingScore == null ? 80 : +this.c.passingScore);
      Object.assign(this.vars, { ScorePercent: pct, ScorePoints: Math.round(got * 100) / 100, ScoreTotal: total, Passed: passed });
      this.quizDone = true; // stops the quiz clock
      this.lms.score(pct);
      this.lms.result(passed);
    }

    resetQuiz(t) {
      for (const s of this.slides) if (s.question) { delete this.answers[s.id]; delete this.memo[s.id]; }
      this.quizStart = null; this.quizDone = false; this.vars.TimeUp = false;
      if (t.value === 'redraw') { this.draws = {}; this.slides = this.expand(); }
      this.review = false;
      const first = this.slides.find(s => s.question);
      this.goto(t.target || (first && first.id));
    }

    reviewQuiz() {
      const first = this.slides.find(s => s.question && this.answers[s.id]);
      if (!first) return;
      this.review = true;
      this.reviewReturn = this.slide.id;
      this.goto(first.id);
    }

    // Completion certificate: course.certificate { title, text } with %vars%; the view shows it printable.
    certificate() {
      const c = this.c.certificate || {};
      return { title: this.text(c.title || (/^ko/i.test(this.c.lang || '') ? '수료증' : 'Certificate of completion')), course: this.c.title || '',
        body: this.text(c.text || (/^ko/i.test(this.c.lang || '') ? '%LearnerName% 님은 %Date%에 %CourseTitle% 과정을 %ScorePercent%점으로 수료하였습니다.'
          : 'This certifies that %LearnerName% completed %CourseTitle% with a score of %ScorePercent%% on %Date%.')) };
    }

    persist() {
      if (this.slide) this.lms.save((this.lb ? this.lb.slide : this.slide).id, JSON.stringify({ v: this.vars, a: this.answers, s: this.visited, d: this.draws, q: this.quizStart }));
    }

    // Quiz time limit (course.timeLimit, seconds) from the first question; at zero, go to course.timeUpSlide or the results slide.
    now() { return Date.now(); }
    timeLeft() {
      if (!this.c.timeLimit || this.quizStart == null || this.quizDone) return null;
      return Math.max(0, this.c.timeLimit * 1000 - (this.now() - this.quizStart));
    }
    // WCAG 2.2.1: learners extend the limit as often as they need (course.timeExtend === false turns this off).
    extendTime() {
      if (this.c.timeExtend === false || this.timeLeft() == null) return;
      this.quizStart += Math.max(60000, this.c.timeLimit * 500); // half the limit, at least a minute
      this.persist();
    }
    checkTime() {
      if (this.timeLeft() !== 0) return;
      this.quizDone = true;
      this.vars.TimeUp = true;
      const results = this.find(this.c.timeUpSlide) || this.slides.find(s => (s.triggers || []).some(t => t.action === 'submitResults'));
      if (results) this.goto(results.id); else { this.submitResults(); this.update(); }
    }

    update() { if (this.view.update) this.view.update(); }
  }

  // ---------- DOM renderer ----------
  function css(style) {
    const out = {};
    for (const k in style || {}) out[k] = typeof style[k] === 'number' && !/opacity|zIndex|fontWeight|lineHeight|columnCount/.test(k) ? style[k] + 'px' : style[k];
    return out;
  }

  // Emphasis (object already on screen) and slide transitions. Emphasis adds to the object's own transform (rotation survives).
  const EMPH = {
    pulse: [{ transform: 'scale(1)' }, { transform: 'scale(1.12)' }, { transform: 'scale(1)' }],
    grow: [{ transform: 'scale(1)' }, { transform: 'scale(1.25)' }, { transform: 'scale(1)' }],
    shake: [{ transform: 'translateX(0)' }, { transform: 'translateX(-10px)' }, { transform: 'translateX(10px)' }, { transform: 'translateX(-6px)' }, { transform: 'translateX(0)' }],
    bounce: [{ transform: 'translateY(0)' }, { transform: 'translateY(-20px)' }, { transform: 'translateY(0)' }, { transform: 'translateY(-8px)' }, { transform: 'translateY(0)' }],
    wobble: [{ transform: 'rotate(0)' }, { transform: 'rotate(-7deg)' }, { transform: 'rotate(6deg)' }, { transform: 'rotate(-3deg)' }, { transform: 'rotate(0)' }],
    spin: [{ transform: 'rotate(0)' }, { transform: 'rotate(360deg)' }],
    flash: [{ opacity: 1 }, { opacity: 0.2 }, { opacity: 1 }, { opacity: 0.2 }, { opacity: 1 }],
  };
  const TRANS = {
    fade: [{ opacity: 0 }, { opacity: 1 }],
    'push-left': [{ transform: 'translateX(100%)' }, { transform: 'none' }], 'push-right': [{ transform: 'translateX(-100%)' }, { transform: 'none' }],
    'push-up': [{ transform: 'translateY(100%)' }, { transform: 'none' }], 'push-down': [{ transform: 'translateY(-100%)' }, { transform: 'none' }],
    wipe: [{ clipPath: 'inset(0 100% 0 0)' }, { clipPath: 'inset(0 0 0 0)' }], circle: [{ clipPath: 'circle(0% at 50% 50%)' }, { clipPath: 'circle(75% at 50% 50%)' }],
    zoom: [{ transform: 'scale(.85)', opacity: 0 }, { transform: 'none', opacity: 1 }],
  };
  const ANIM = {
    fade: [{ opacity: 0 }, { opacity: 1 }],
    'fly-left': [{ transform: 'translateX(-120%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    'fly-right': [{ transform: 'translateX(120%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    'fly-top': [{ transform: 'translateY(-120%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    'fly-bottom': [{ transform: 'translateY(120%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    zoom: [{ transform: 'scale(.2)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    spin: [{ transform: 'rotate(-180deg) scale(.4)', opacity: 0 }, { transform: 'none', opacity: 1 }],
  };

  // WebVTT or SRT -> [{a, b, text}] in ms.
  function parseVtt(text) {
    const ts = s => {
      const p = s.trim().replace(',', '.').split(':').map(Number);
      return (p.length === 3 ? p[0] * 3600 + p[1] * 60 + p[2] : p[0] * 60 + p[1]) * 1000;
    };
    const cues = [];
    for (const block of String(text || '').replace(/\r/g, '').split(/\n\n+/)) {
      const lines = block.split('\n'), i = lines.findIndex(l => l.includes('-->'));
      if (i < 0) continue;
      const [a, b] = lines[i].split('-->');
      cues.push({ a: ts(a), b: ts(b.trim().split(/\s/)[0]), text: lines.slice(i + 1).join('\n') });
    }
    return cues;
  }

  // Media credits (same format as src/credits.js; duplicated because the player ships as one file).
  const creditText = c => (c.title ? `“${c.title}”` : 'Untitled') + (c.creator ? ` by ${c.creator}` : '') + (c.license ? `, ${c.license}` : '') + (c.source ? ` (via ${c.source})` : '');
  function collectCredits(c) {
    const out = [], seen = new Set();
    for (const s of [...(c.slides || []), ...(c.masters || []), ...(c.banks || []).flatMap(b => b.slides || [])]) {
      for (const o of [...(s.objects || []), ...(s.layers || []).flatMap(l => l.objects || [])]) {
        const k = o.credit && (o.credit.url || creditText(o.credit));
        if (k && !seen.has(k) && (o.credit.title || o.credit.creator || o.credit.license)) { seen.add(k); out.push(o.credit); }
      }
    }
    return out;
  }

  // Equirectangular image on the inside of a sphere: one full-screen triangle pair, the fragment shader turns each pixel into a
  // view ray and looks up longitude/latitude. Yaw 0 = the image's left edge, as in the flat fallback, so hotspot angles agree.
  function sphereGl(e, o) {
    const doc = e.ownerDocument, canvas = doc.createElement('canvas');
    const gl = canvas.getContext('webgl2', { preserveDrawingBuffer: true });
    if (!gl) return null;
    canvas.className = 'os-pano-gl';
    const dpr = Math.min(2, G.devicePixelRatio || 1);
    canvas.width = Math.round(o.w * dpr); canvas.height = Math.round(o.h * dpr);
    const sh = (type, src) => { const x = gl.createShader(type); gl.shaderSource(x, src); gl.compileShader(x); return x; };
    const prog = gl.createProgram();
    gl.attachShader(prog, sh(gl.VERTEX_SHADER, '#version 300 es\nin vec2 p; out vec2 v; void main(){ v = p; gl_Position = vec4(p, 0., 1.); }'));
    gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, `#version 300 es
precision highp float; in vec2 v; out vec4 c; uniform sampler2D t; uniform float yaw, pitch, f, asp;
void main(){
  vec3 d = normalize(vec3(v.x * f, v.y * f / asp, 1.));
  d = vec3(d.x, d.y * cos(pitch) + d.z * sin(pitch), -d.y * sin(pitch) + d.z * cos(pitch));
  d = vec3(d.x * cos(yaw) + d.z * sin(yaw), d.y, -d.x * sin(yaw) + d.z * cos(yaw));
  float lon = atan(d.x, d.z), lat = asin(clamp(d.y, -1., 1.));
  c = texture(t, vec2(fract(lon / 6.2831853), .5 - lat / 3.1415927));
}`));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return null;
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p');
    gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const u = n => gl.getUniformLocation(prog, n), api = { canvas, ok: false, last: null };
    api.draw = (yaw, pitch, fov) => {
      api.last = [yaw, pitch, fov];
      if (!api.ok) return;
      const r = Math.PI / 180;
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform1f(u('yaw'), yaw * r); gl.uniform1f(u('pitch'), pitch * r); gl.uniform1f(u('f'), Math.tan(fov * r / 2)); gl.uniform1f(u('asp'), o.w / o.h);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    };
    const img = new G.Image();
    img.crossOrigin = /^https?:/i.test(o.src || '') ? 'anonymous' : null;
    img.onload = () => {
      try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); } catch (x) { canvas.remove(); e._gl = null; return; } // tainted: flat view
      api.ok = true;
      e.prepend(canvas);
      e.dispatchEvent(new G.Event('os-pano-ready'));
      if (api.last) api.draw(...api.last);
    };
    img.src = o.src || '';
    return api;
  }

  const FORM = { input: 1, slider: 1, select: 1 };
  const NO_TEXT = { image: 1, audio: 1, video: 1, input: 1, slider: 1, select: 1, web: 1, pano: 1, check: 1, radio: 1, dial: 1, zoom: 1 };
  // YouTube / Vimeo links in a video object play in the site's own embed (no timeline sync, the site's controls).
  function embedUrl(src) {
    const u = String(src || '').trim(), yt = u.match(/^https:\/\/(?:www\.)?(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([\w-]{6,})/), vm = u.match(/^https:\/\/(?:www\.)?vimeo\.com\/(\d+)/);
    return yt ? 'https://www.youtube-nocookie.com/embed/' + yt[1] : vm ? 'https://player.vimeo.com/video/' + vm[1] : null;
  }

  const slug = s => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-'); // letters of any script: Korean style names stay distinct
  // Text styles (course.textStyles: { Heading: {fontSize, fontWeight, color, …} }) become classes, so a style edit restyles every use.
  const textStyleCss = c => Object.entries((c && c.textStyles) || {}).map(([n, st]) =>
    `.os-ts-${slug(n)} { ${Object.entries(css(st)).map(([k, v]) => k.replace(/[A-Z]/g, m => '-' + m.toLowerCase()) + ':' + String(v).replace(/[;{}<]/g, '')).join(';')} }`).join('\n');

  // Picture effects for any object: crop (o.crop {l,t,r,b} %), recolor, brightness/contrast, shadow, glow, reflection, soft edges,
  // and a freeform click area (o.clip: "x,y x,y …" in %).
  const RECOLOR = { grayscale: 'grayscale(1)', sepia: 'sepia(1)', washout: 'brightness(1.35) contrast(.55)', dark: 'brightness(.6)', invert: 'invert(1)' };
  function fx(o) {
    const out = {}, f = [], e = o.effects || {};
    if (RECOLOR[o.recolor]) f.push(RECOLOR[o.recolor]);
    if (o.brightness != null && o.brightness !== '') f.push(`brightness(${+o.brightness / 100})`);
    if (o.contrast != null && o.contrast !== '') f.push(`contrast(${+o.contrast / 100})`);
    if (e.shadow) f.push(`drop-shadow(${+e.shadowX || 4}px ${+e.shadowY || 4}px ${+e.shadowBlur || 8}px ${e.shadowColor || '#0006'})`);
    if (e.glow) f.push(`drop-shadow(0 0 ${+e.glowSize || 8}px ${e.glowColor || '#ffd33d'})`);
    if (f.length) out.filter = f.join(' ');
    if (e.reflect) out.webkitBoxReflect = 'below 2px linear-gradient(transparent 55%, #0005)';
    if (e.soft) {
      const r = +e.soft || 12;
      out.maskImage = out.webkitMaskImage = `linear-gradient(90deg,transparent,#000 ${r}px,#000 calc(100% - ${r}px),transparent),linear-gradient(transparent,#000 ${r}px,#000 calc(100% - ${r}px),transparent)`;
      out.maskComposite = 'intersect';
    }
    const c = o.crop;
    if (c && (o.type === 'image' || o.type === 'video')) out.objectViewBox = `inset(${+c.t || 0}% ${+c.r || 0}% ${+c.b || 0}% ${+c.l || 0}%)`;
    if (o.clip) out.clipPath = `polygon(${String(o.clip).trim().split(/\s+/).map(p => p.split(',').map(v => +v + '%').join(' ')).join(',')})`;
    return out;
  }

  // Table object: o.rows = [[cell, …], …]; o.header: first row is a header row.
  function tableNode(doc, o, sub) {
    const t = doc.createElement('table');
    t.className = 'os-table';
    (o.rows || []).forEach((row, i) => {
      const tr = t.insertRow(), head = i === 0 && o.header;
      for (const cell of row) { const c = doc.createElement(head ? 'th' : 'td'); if (head) c.scope = 'col'; c.textContent = sub(String(cell == null ? '' : cell)); tr.append(c); }
    });
    if (o.alt) t.setAttribute('aria-label', o.alt);
    return t;
  }

  // Equation object: a LaTeX subset (fractions, roots, scripts, Greek, common operators, \text) to MathML, which Chromium draws natively.
  const GREEK = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Phi Psi Omega'.split(' ');
  const GREEK_CH = 'αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ';
  const MOPS = { times: '×', cdot: '·', pm: '±', mp: '∓', div: '÷', le: '≤', leq: '≤', ge: '≥', geq: '≥', ne: '≠', neq: '≠', approx: '≈', infty: '∞', sum: '∑', prod: '∏',
    int: '∫', to: '→', rightarrow: '→', leftarrow: '←', partial: '∂', nabla: '∇', in: '∈', cdots: '⋯', ldots: '…', circ: '∘', sim: '∼', equiv: '≡', propto: '∝' };
  const FUNCS = /^(sin|cos|tan|log|ln|exp|lim|max|min)$/;
  function latexToMathml(src) {
    const esc = x => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    const toks = String(src || '').match(/\\(?:text|mathrm)\{[^{}]*\}|\\[a-zA-Z]+|\\.|[0-9]+(?:\.[0-9]+)?|[a-zA-Z]|\S/g) || [];
    let i = 0;
    const group = () => { const out = []; while (i < toks.length && toks[i] !== '}') out.push(scripted()); return out.length === 1 ? out[0] : '<mrow>' + out.join('') + '</mrow>'; };
    const arg = () => { if (toks[i] === '{') { i++; const g = group(); i++; return g; } return atom(); };
    function atom() {
      const t = toks[i++];
      if (t == null) return '<mrow></mrow>';
      if (t === '{') { const g = group(); i++; return g; }
      if (t === '\\frac') { const a = arg(), b = arg(); return `<mfrac>${a}${b}</mfrac>`; }
      if (t === '\\sqrt') {
        if (toks[i] === '[') { i++; const n = []; while (i < toks.length && toks[i] !== ']') n.push(scripted()); i++; return `<mroot>${arg()}<mrow>${n.join('')}</mrow></mroot>`; }
        return `<msqrt>${arg()}</msqrt>`;
      }
      if (/^\\(text|mathrm)\{/.test(t)) return `<mtext>${esc(t.slice(t.indexOf('{') + 1, -1)).replace(/^ | $/g, ' ')}</mtext>`; // keeps edge spaces
      if (t === '\\left' || t === '\\right') { const d = toks[i++] || ''; return `<mo>${esc(d === '.' ? '' : d.replace(/^\\/, ''))}</mo>`; }
      if (t[0] === '\\') {
        const n = t.slice(1), g = GREEK.indexOf(n);
        if (g >= 0) return `<mi>${GREEK_CH[g]}</mi>`;
        if (MOPS[n]) return `<mo>${MOPS[n]}</mo>`;
        if (FUNCS.test(n)) return `<mi>${n}</mi>`;
        return `<mo>${esc(n.length === 1 ? n : t)}</mo>`; // \{ \} \, … or an unknown command shown as typed
      }
      if (/^[0-9]/.test(t)) return `<mn>${t}</mn>`;
      if (/^[a-zA-Z]$/.test(t)) return `<mi>${t}</mi>`;
      return `<mo>${esc(t)}</mo>`;
    }
    function scripted() {
      const base = atom();
      let sb = null, sp = null;
      while (toks[i] === '_' || toks[i] === '^') { if (toks[i++] === '_') sb = arg(); else sp = arg(); }
      return sb && sp ? `<msubsup>${base}${sb}${sp}</msubsup>` : sb ? `<msub>${base}${sb}</msub>` : sp ? `<msup>${base}${sp}</msup>` : base;
    }
    const body = [];
    while (i < toks.length) { if (toks[i] === '}') { i++; continue; } body.push(scripted()); }
    return `<math display="block"><mrow>${body.join('')}</mrow></math>`;
  }
  function mathNode(doc, o) {
    const box = doc.createElement('div');
    box.className = 'os-math';
    box.innerHTML = latexToMathml(o.latex);
    const m = box.firstChild;
    if (m && m.setAttribute) m.setAttribute('aria-label', o.alt || o.latex || '');
    return box;
  }

  // Chart object: o.chart = { kind: bar|line|pie, title, labels: [], series: [{ name, values: [], color }] } as SVG, with the data
  // spelled out for screen readers.
  const PALETTE = ['#2563eb', '#dc2626', '#16a34a', '#d97706', '#7c3aed', '#0891b2', '#db2777'];
  function chartSvg(doc, o) {
    const NS = 'http://www.w3.org/2000/svg', ch = o.chart || {}, W = o.w || 400, H = o.h || 260, labels = ch.labels || [], series = ch.series || [];
    const svg = doc.createElementNS(NS, 'svg');
    const add = (tag, at, txt) => { const n = doc.createElementNS(NS, tag); for (const k in at) n.setAttribute(k, at[k]); if (txt != null) n.textContent = txt; svg.append(n); return n; };
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('class', 'os-chart'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', o.alt || [ch.title, ...series.map(s => `${s.name || ''}: ${labels.map((l, i) => `${l} ${(s.values || [])[i]}`).join(', ')}`)].filter(Boolean).join('. '));
    const col = (s, i) => s.color || PALETTE[i % PALETTE.length], fs = 12;
    if (ch.title) add('text', { x: W / 2, y: 16, 'text-anchor': 'middle', 'font-weight': 700, 'font-size': 14, fill: 'currentColor' }, ch.title);
    const top = ch.title ? 28 : 10;
    if (ch.kind === 'pie') {
      const vals = (series[0] || {}).values || [], tot = vals.reduce((a, b) => a + (+b || 0), 0) || 1, r = Math.min(W * 0.6, H - top - 10) / 2, cx = r + 10, cy = top + r;
      let a0 = -Math.PI / 2;
      vals.forEach((v, i) => {
        const a1 = a0 + (+v || 0) / tot * 2 * Math.PI, big = a1 - a0 > Math.PI ? 1 : 0, p = a => [cx + r * Math.cos(a), cy + r * Math.sin(a)];
        add('path', { d: `M${cx} ${cy}L${p(a0)}A${r} ${r} 0 ${big} 1 ${p(a1)}Z`, fill: PALETTE[i % PALETTE.length], stroke: '#fff' });
        add('text', { x: 2 * r + 26, y: top + 14 + i * 18, 'font-size': fs, fill: PALETTE[i % PALETTE.length] }, `■ ${labels[i] || ''} (${Math.round((+v || 0) / tot * 100)}%)`);
        a0 = a1;
      });
      return svg;
    }
    const all = series.flatMap(s => (s.values || []).map(Number)), max = Math.max(1, ...all), L = 34, B = H - 22, R = W - 8, n = Math.max(1, labels.length), step = (R - L) / n;
    add('line', { x1: L, y1: top, x2: L, y2: B, stroke: '#888' }); add('line', { x1: L, y1: B, x2: R, y2: B, stroke: '#888' });
    for (const f of [0, 0.5, 1]) add('text', { x: L - 4, y: B - (B - top) * f + 4, 'text-anchor': 'end', 'font-size': fs - 2, fill: 'currentColor' }, +(max * f).toFixed(1));
    labels.forEach((l, i) => add('text', { x: L + step * (i + 0.5), y: H - 6, 'text-anchor': 'middle', 'font-size': fs - 1, fill: 'currentColor' }, l));
    const y = v => B - (B - top) * (+v || 0) / max;
    series.forEach((s, si) => {
      const vs = s.values || [];
      if (ch.kind === 'line') add('polyline', { points: vs.map((v, i) => `${L + step * (i + 0.5)},${y(v)}`).join(' '), fill: 'none', stroke: col(s, si), 'stroke-width': 2.5 });
      else { const bw = step * 0.8 / Math.max(1, series.length); vs.forEach((v, i) => add('rect', { x: L + step * i + step * 0.1 + bw * si, y: y(v), width: Math.max(1, bw - 1), height: B - y(v), fill: col(s, si) })); }
    });
    if (series.length > 1) series.forEach((s, si) => add('text', { x: R, y: top + 12 + si * 14, 'text-anchor': 'end', 'font-size': fs - 1, fill: col(s, si) }, '■ ' + (s.name || '')));
    return svg;
  }

  // ---------- Object body (shared with the editor's stage, which loads this file) ----------
  // Rich text: o.rich = [{ list?: 'ul'|'ol', runs: [{ t, b, i, u, color, href }] }]; o.text keeps its plain text for
  // older readers (handout, find, screen-reader fallbacks). Shapes: o.shape line|arrow|callout draw as SVG with fill/stroke.
  const richPlain = rich => (rich || []).map(p => (p.runs || []).map(r => r.t).join('')).join('\n');
  const safeHref = h => (/^(https?:|mailto:)/i.test(String(h || '').trim()) ? String(h).trim() : null);
  function richNodes(doc, rich, sub) {
    const box = doc.createElement('div');
    box.className = 'os-rich';
    let lists = []; // open lists, outermost first; p.level nests (0 = top)
    for (const p of rich || []) {
      let line;
      if (p.list) {
        const tag = p.list === 'ol' ? 'ol' : 'ul', lv = Math.max(0, Math.min(+p.level || 0, lists.length));
        lists.length = Math.min(lists.length, lv + 1);
        if (lists[lv] && lists[lv].localName !== tag) lists.length = lv;
        if (!lists[lv]) {
          const l = doc.createElement(tag), host = lv ? lists[lv - 1].lastElementChild || lists[lv - 1] : box;
          host.append(l); lists[lv] = l;
        }
        lists[lv].append(line = doc.createElement('li'));
      } else { lists = []; box.append(line = doc.createElement('p')); }
      if (p.style) { line.className = 'os-ts-' + slug(p.style); line.dataset.style = p.style; }
      if (p.align) line.style.textAlign = p.align;
      if (p.space != null && p.space !== '') line.style.marginBottom = +p.space + 'px';
      if (+p.indent > 0) line.style.paddingLeft = +p.indent + 'px';
      for (const r of p.runs || []) {
        const href = safeHref(r.href), s = doc.createElement(href ? 'a' : 'span');
        s.textContent = sub(r.t);
        if (href) Object.assign(s, { href, target: '_blank', rel: 'noopener' });
        if (r.b) s.style.fontWeight = '700';
        if (r.i) s.style.fontStyle = 'italic';
        if (r.u || r.s) s.style.textDecoration = [r.u && 'underline', r.s && 'line-through'].filter(Boolean).join(' ');
        if (r.color) s.style.color = r.color;
        if (r.size) s.style.fontSize = +r.size + 'px';
        if (r.font) s.style.fontFamily = r.font;
        if (r.bg) s.style.background = r.bg;
        line.append(s);
      }
      if (!line.textContent) line.append(doc.createElement('br')); // an empty paragraph keeps its line
    }
    return box;
  }

  // Outlines in a 0–100 box (stretched to the object); a function builds one from the object's options.
  const ring = (n, r, off) => Array.from({ length: n }, (_, i) => { const a = (i / n) * 2 * Math.PI - Math.PI / 2 + (off || 0); return [50 + r * Math.cos(a), 50 + r * Math.sin(a)]; });
  const poly = pts => 'M' + pts.map(p => p.map(v => +v.toFixed(2)).join(' ')).join('L') + 'Z';
  const SHAPES = {
    line: 'M0 50H100',
    arrow: 'M0 30H70V5L100 50 70 95V70H0Z',
    callout: 'M6 0H94Q100 0 100 6V64Q100 70 94 70H45L20 100 28 70H6Q0 70 0 64V6Q0 0 6 0Z',
    triangle: 'M50 0L100 100H0Z',
    diamond: 'M50 0L100 50 50 100 0 50Z',
    cursor: 'M0 0V80L22 62 36 100 50 94 36 57H64Z',
    star: o => { const n = Math.max(3, +o.points || 5), out = ring(n, 50), inn = ring(n, 50 * (+o.inner || 0.45), Math.PI / n); return poly(out.flatMap((p, i) => [p, inn[i]])); },
    polygon: o => poly(ring(Math.max(3, +o.sides || 6), 50)),
    freeform: o => String(o.path || ''), // pen tool output, same 0–100 box
  };
  const shapePath = o => { const v = SHAPES[o.shape]; return typeof v === 'function' ? v(o) : v; };
  const flipOf = o => (o.flipH || o.flipV) && `scale(${o.flipH ? -1 : 1},${o.flipV ? -1 : 1})`;
  function shapeSvg(doc, o) {
    const NS = 'http://www.w3.org/2000/svg', svg = doc.createElementNS(NS, 'svg'), path = doc.createElementNS(NS, 'path');
    for (const [k, v] of [['viewBox', '0 0 100 100'], ['preserveAspectRatio', 'none'], ['class', 'os-svg'], ['aria-hidden', 'true']]) svg.setAttribute(k, v);
    for (const [k, v] of [['d', shapePath(o)], ['fill', o.shape === 'line' || (o.shape === 'freeform' && !o.closed) ? 'none' : o.fill || '#ddf4ff'], ['stroke', o.stroke || '#54aeff'],
      ['stroke-width', o.strokeWidth == null || o.strokeWidth === '' ? 2 : o.strokeWidth], ['vector-effect', 'non-scaling-stroke']]) path.setAttribute(k, v);
    if (flipOf(o)) svg.style.transform = flipOf(o); // flip the outline, not the text on it
    svg.append(path);
    return svg;
  }
  // Children of a text-bearing object; `text` is a state's plain-text override, `sub` applies %var%.
  function objBody(doc, o, text, sub) {
    if (o.type === 'table') return [tableNode(doc, o, sub)];
    if (o.type === 'math') return [mathNode(doc, o)];
    if (o.type === 'chart') return [chartSvg(doc, o)];
    const kids = SHAPES[o.shape] ? [shapeSvg(doc, o)] : [];
    if (text) kids.push(doc.createTextNode(sub(text)));
    else if (o.rich) kids.push(richNodes(doc, o.rich, sub));
    else if (o.text) kids.push(doc.createTextNode(sub(o.text)));
    return kids;
  }
  // Extra inline style: rotation for any object, flip for pictures (SVG shapes flip their outline), callout text above the tail.
  function geo(o, look) {
    const out = {}, t = [o.rotate ? `rotate(${+o.rotate}deg)` : '', (o.type === 'image' || o.type === 'video') && flipOf(o)].filter(Boolean).join(' ');
    if (t) out.transform = t;
    Object.assign(out, fx(o));
    if (o.shape === 'callout' && (look || {}).padding == null && (look || {}).paddingBottom == null) out.paddingBottom = Math.round(o.h * 0.3) + 'px';
    return out;
  }
  // Shrink to fit: step the font size down until the content fits the box. Needs the element laid out (not hidden).
  function autofit(e, o) {
    if (!o.autofit || e.hidden) return;
    let fs = parseFloat(G.getComputedStyle(e).fontSize) || 20;
    while (e.scrollHeight > e.clientHeight + 1 && fs > 8) e.style.fontSize = --fs + 'px';
  }
  // Audio/video edit, non-destructive: o.trimStart / o.trimEnd (ms into the file), o.volume (0–1), o.fadeIn / o.fadeOut (ms).
  const clipMs = (o, fileMs) => Math.max(0, Math.min(fileMs, +o.trimEnd || Infinity) - (+o.trimStart || 0));
  function gainAt(o, local, len) { // local and len in ms, from the clip start
    let g = o.volume == null || o.volume === '' ? 1 : +o.volume;
    const fi = +o.fadeIn || 0, fo = +o.fadeOut || 0;
    if (fi && local < fi) g *= Math.max(0, local / fi);
    if (fo && len && local > len - fo) g *= Math.max(0, (len - local) / fo);
    return Math.max(0, Math.min(1, g));
  }
  const fontCss = fonts => (fonts || []).filter(f => f.family && f.src)
    .map(f => `@font-face { font-family: "${String(f.family).replace(/["\\]/g, '')}"; src: url("${String(f.src).replace(/["\\]/g, '')}"); font-display: swap; }`).join('\n');

  // Rise-style page (slide.page.blocks): one responsive column instead of the fixed stage, so it reflows on phones.
  // `sub` applies %var%; `quiz` (player only) = { answer(blockId, picked) -> ok, answered(blockId) -> { ok, r } }.
  function pageNodes(doc, s, sub, quiz) {
    const mk = (tag, cls, props) => Object.assign(doc.createElement(tag), cls ? { className: cls } : {}, props);
    const page = mk('article', 'os-page-body');
    for (const b of (s.page && s.page.blocks) || []) {
      let n;
      if (b.type === 'heading') n = mk('h2', 'os-b-heading', { textContent: sub(b.text || '') });
      else if (b.type === 'text') { n = mk('div', 'os-b-text'); n.append(...objBody(doc, b, null, sub)); }
      else if (b.type === 'image') {
        n = mk('figure', 'os-b-image');
        n.append(mk('img', '', { src: b.src || '', alt: b.alt || '' }));
        if (b.caption) n.append(mk('figcaption', '', { textContent: sub(b.caption) }));
      } else if (b.type === 'divider') n = mk('hr', 'os-b-divider');
      else if (b.type === 'accordion') {
        n = mk('div', 'os-b-accordion');
        for (const it of b.items || []) { const d = mk('details'); d.append(mk('summary', '', { textContent: sub(it.title || '') }), mk('div', 'os-b-more', { textContent: sub(it.text || '') })); n.append(d); }
      } else if (b.type === 'tabs') {
        n = mk('div', 'os-b-tabs');
        const list = mk('div', 'os-b-tablist'), panels = [], tabs = [];
        list.setAttribute('role', 'tablist');
        const pick = i => tabs.forEach((t, j) => { t.setAttribute('aria-selected', i === j); t.tabIndex = i === j ? 0 : -1; panels[j].hidden = i !== j; });
        (b.items || []).forEach((it, i) => {
          const t = mk('button', '', { type: 'button', textContent: sub(it.title || ''), id: b.id + '-t' + i, onclick: () => pick(i) });
          t.setAttribute('role', 'tab'); t.setAttribute('aria-controls', b.id + '-p' + i);
          t.onkeydown = e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const j = (i + d + tabs.length) % tabs.length; pick(j); tabs[j].focus(); } };
          const p = mk('div', 'os-b-panel', { id: b.id + '-p' + i, textContent: sub(it.text || '') });
          p.setAttribute('role', 'tabpanel'); p.setAttribute('aria-labelledby', t.id);
          tabs.push(t); panels.push(p); list.append(t);
        });
        n.append(list, ...panels);
        if (tabs.length) pick(0);
      } else if (b.type === 'quiz') {
        const q = b.question || {}, multi = (q.correct || []).length > 1, done = quiz && quiz.answered(b.id);
        n = mk('fieldset', 'os-b-quiz');
        n.append(mk('legend', '', { textContent: sub(q.prompt || '') }));
        const inputs = (q.choices || []).map(c => {
          const i = mk('input', '', { type: multi ? 'checkbox' : 'radio', name: b.id, value: c.id, checked: !!(done && done.r.includes(c.id)), disabled: !quiz || !!done });
          const l = mk('label', 'os-b-choice');
          l.append(i, mk('span', '', { textContent: sub(c.text || '') }));
          n.append(l);
          return i;
        });
        const fb = mk('p', 'os-b-feedback');
        fb.setAttribute('aria-live', 'polite');
        const show = ok => { fb.textContent = ok ? sub((q.feedback && q.feedback.correct) || 'Correct.') : sub((q.feedback && q.feedback.incorrect) || 'Not quite.'); fb.className = 'os-b-feedback ' + (ok ? 'ok' : 'no'); };
        const submit = mk('button', 'os-b-submit', { type: 'button', textContent: q.submit || 'Submit', disabled: !quiz || !!done, onclick: () => {
          const picked = inputs.filter(i => i.checked).map(i => i.value);
          if (!picked.length) return;
          inputs.forEach(i => { i.disabled = true; }); submit.disabled = true;
          show(quiz.answer(b.id, picked));
        } });
        n.append(submit, fb);
        if (done) show(done.ok);
      } else continue;
      n.dataset.block = b.id;
      page.append(n);
    }
    return page;
  }

  // Player chrome labels; course.player.labels overrides any of them (translation, house wording).
  const LABELS = {
    menu: 'Menu', prev: 'Previous slide', next: 'Next slide', play: 'Play', pause: 'Pause', seek: 'Seek', captions: 'Captions', speed: 'Playback speed',
    volume: 'Volume', resources: 'Resources', glossary: 'Glossary', notes: 'Notes', credits: 'Credits', mediaCredits: 'Media credits', review: 'Review comments',
    resumeTitle: 'Resume where you left off?', resumeYes: 'Resume', resumeNo: 'Start over', close: 'Close', print: 'Print', timeLeft: 'Time left',
    textView: 'Text view', bigger: 'Larger text', smaller: 'Smaller text',
    moreTime: 'More time', timeWarn: 'Less than a minute left. Press More time to add time.', timeAdded: 'Time added',
    display: 'Display settings', highContrast: 'High contrast', readable: 'Easy-to-read text and spacing', ccSize: 'Caption size',
    ccNormal: 'Normal', ccLarge: 'Large', ccXl: 'Extra large', ccSolid: 'Solid caption background', motion: 'Reduce motion',
    prefsNote: 'Saved in this browser for every course.', reset: 'Reset',
  };
  // Courses whose language is Korean get Korean chrome (player.labels still wins).
  const LABELS_KO = {
    menu: '메뉴', prev: '이전 슬라이드', next: '다음 슬라이드', play: '재생', pause: '일시 정지', seek: '탐색', captions: '자막', speed: '재생 속도', volume: '볼륨',
    resources: '자료', glossary: '용어집', notes: '노트', credits: '저작권', mediaCredits: '미디어 저작권 표시', review: '검토 의견',
    resumeTitle: '이전에 보던 곳부터 이어서 볼까요?', resumeYes: '이어 보기', resumeNo: '처음부터', close: '닫기', print: '인쇄', timeLeft: '남은 시간',
    textView: '텍스트 보기', bigger: '글자 크게', smaller: '글자 작게',
    moreTime: '시간 연장', timeWarn: '남은 시간이 1분이 안 됩니다. 시간 연장을 누르면 시간이 늘어납니다.', timeAdded: '시간을 늘렸습니다',
    display: '화면 설정', highContrast: '고대비', readable: '읽기 쉬운 글꼴과 간격', ccSize: '자막 크기',
    ccNormal: '보통', ccLarge: '크게', ccXl: '아주 크게', ccSolid: '자막 배경 불투명하게', motion: '움직임 줄이기',
    prefsNote: '이 브라우저의 모든 코스에 적용됩니다.', reset: '기본값으로',
  };

  function mount(root, eng, opts) {
    opts = opts || {};
    const doc = root.ownerDocument, c = eng.c, W = (c.size && c.size.w) || 960, H = (c.size && c.size.h) || 540;
    // Learner display settings (Display settings panel), kept per browser for every course: high contrast, easy-to-read
    // text, caption size and background, reduced motion (on top of the system setting).
    const PREFS = 'openstory-prefs';
    let prefs = {};
    try { prefs = JSON.parse(G.localStorage.getItem(PREFS)) || {}; } catch (e) { /* storage blocked */ }
    const osReduce = !!(G.matchMedia && G.matchMedia('(prefers-reduced-motion: reduce)').matches);
    let reduce = osReduce || !!prefs.motion;
    const el = (tag, cls, props) => { const e = doc.createElement(tag); if (cls) e.className = cls; return Object.assign(e, props); };
    const theme = c.theme || {};
    if (theme.accent) root.style.setProperty('--os-accent', theme.accent);
    if (theme.text) root.style.setProperty('--os-text', theme.text);
    if (theme.font) root.style.setProperty('--os-font', theme.font);
    if (c.dir) doc.documentElement.dir = c.dir;
    const P = c.player || {}, L = Object.assign({}, LABELS, /^ko/i.test(c.lang || '') ? LABELS_KO : {}, P.labels), rs = doc.documentElement.style;
    for (const [k, v] of [['--os-chrome', P.background], ['--os-chrome-text', P.color], ['--os-ui-accent', P.accent], ['--os-ui-font', P.font]]) if (v) rs.setProperty(k, v);
    if ((c.fonts || []).length && doc.head) doc.head.append(Object.assign(doc.createElement('style'), { textContent: fontCss(c.fonts) }));
    if (c.textStyles && doc.head) doc.head.append(Object.assign(doc.createElement('style'), { textContent: textStyleCss(c) }));

    root.innerHTML = '';
    const body = el('div', 'os-body'), side = el('aside', 'os-side'), wrap = el('div', 'os-wrap'), stage = el('div', 'os-stage'), cc = el('div', 'os-cc');
    const bar = el('nav', 'os-bar'), live = el('div', 'os-sr');
    live.setAttribute('aria-live', 'polite');
    side.hidden = true;
    stage.setAttribute('role', 'region');
    const pageEl = el('div', 'os-page', { hidden: true }); // block pages scroll here instead of the fixed stage
    wrap.append(stage, pageEl, cc);
    const cs = c.captionStyle || {};
    function applyPrefs() {
      root.classList.toggle('os-hc', !!prefs.contrast);
      root.classList.toggle('os-readable', !!prefs.readable);
      reduce = osReduce || !!prefs.motion;
      const big = { l: 26, xl: 34 }[prefs.ccSize];
      Object.assign(cc.style, { fontSize: big ? big + 'px' : cs.size ? cs.size + 'px' : '', color: prefs.contrast ? '#ffd400' : cs.color || '',
        background: prefs.ccSolid || prefs.contrast ? '#000' : cs.background || '', fontFamily: prefs.readable ? '' : cs.font || '' },
      cs.position === 'top' ? { top: '12px', bottom: 'auto' } : {});
    }
    const savePrefs = () => { try { G.localStorage.setItem(PREFS, JSON.stringify(prefs)); } catch (e) { /* storage blocked */ } applyPrefs(); };
    applyPrefs();
    // Swipe (touch only, so mouse drags and object drags are untouched).
    let sw = null;
    wrap.addEventListener('pointerdown', ev => { const t = ev.target.closest && ev.target.closest('.os-obj'); sw = ev.pointerType === 'touch' && !(t && t.onpointerdown) ? [ev.clientX, ev.clientY] : null; });
    wrap.addEventListener('pointerup', ev => {
      if (!sw) return;
      const dx = ev.clientX - sw[0], dy = ev.clientY - sw[1]; sw = null;
      if (Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy)) eng.swipe(dx < 0 ? 'left' : 'right');
    });
    body.append(side, wrap);
    // Preview debugger (previews only, never in published packages): live variables you can edit, every trigger decision
    // (ran / else / conditions false / disabled), variable changes and jumps, and a slide picker.
    const narrow = G.innerWidth < 900, dbg = opts.debug ? { el: el('aside', narrow ? 'os-debug closed' : 'os-debug'), log: [], open: !narrow, frame: 0 } : null; // narrow (e.g. the editor's live pane): starts collapsed
    // Display names in the log (object name or text, layer and slide titles, "next"/"previous"); raw ids go in the tooltip.
    const nameOf = id => {
      if (!id) return '';
      if (id === 'next' || id === 'prev') return id === 'next' ? 'next slide' : 'previous slide';
      const o = eng.obj(id) || eng.c.slides.flatMap(sl => eng.objects(sl)).find(x => x.id === id);
      if (o) return o.name || String(o.text || o.alt || o.id).slice(0, 24);
      const l = eng.c.slides.flatMap(sl => sl.layers || []).find(x => x.id === id), sl = eng.c.slides.find(x => x.id === id);
      return l ? `layer “${l.title || id}”` : sl ? `“${sl.title || id}”` : id;
    };
    const drawDebug = () => {
      if (!dbg) return;
      dbg.frame = 0;
      const typing = dbg.el.contains(doc.activeElement) && doc.activeElement.tagName === 'INPUT';
      const head = el('div', 'os-dbg-head', {}), toggle = el('button', '', { textContent: dbg.open ? '⟩' : '⟨', title: dbg.open ? 'Hide debugger' : 'Show debugger', onclick: () => { dbg.open = !dbg.open; drawDebug(); fit(); } });
      head.append(el('b', '', { textContent: 'Debugger' }), toggle);
      if (!dbg.open) { dbg.el.className = 'os-debug closed'; dbg.el.replaceChildren(head); return; }
      dbg.el.className = 'os-debug';
      const jump = el('select', '', { onchange: e => eng.goto(e.target.value) });
      jump.setAttribute('aria-label', 'Go to slide');
      for (const s of eng.slides) jump.append(el('option', '', { value: s.id, textContent: s.title || s.id, selected: s === eng.slide }));
      const vars = el('table', 'os-dbg-vars');
      const names = Object.keys(eng.vars), builtins = ['SlideNumber', 'SlideCount', 'ProgressPercent', 'LearnerName'].filter(n => !names.includes(n));
      for (const n of names) {
        const v = eng.vars[n], input = el('input', '', { value: String(v), onchange: e => eng.setVar(n, parseVal(e.target.value)) });
        input.setAttribute('aria-label', 'Value of ' + n);
        const tr = el('tr'); tr.append(el('th', '', { textContent: n }), el('td', '', {})); tr.lastChild.append(input); vars.append(tr);
      }
      for (const n of builtins) { const tr = el('tr', 'ro'); tr.append(el('th', '', { textContent: n }), el('td', '', { textContent: String(eng.v(n)) })); vars.append(tr); }
      const log = el('ol', 'os-dbg-log');
      for (const e of dbg.log.slice(0, 80)) {
        const t = e.t || {}, li = el('li', 'k-' + e.kind);
        const text = e.kind === 'var' ? `${e.name}: ${JSON.stringify(e.old)} → ${JSON.stringify(e.val)}` : e.kind === 'slide' ? `→ slide “${e.title}”`
          : `${t.event}${t.source ? ' ' + nameOf(t.source) : ''} → ${(e.kind === 'else' ? t.else : t).action} ${nameOf((e.kind === 'else' ? t.else : t).target)}`;
        li.append(el('span', 'tag', { textContent: { run: 'ran', else: 'else', false: 'no', skip: 'off', var: 'var', slide: 'go' }[e.kind] }), el('span', '', { textContent: text }));
        const tt = e.t ? (e.kind === 'else' ? e.t.else : e.t) : null;
        if (tt) li.title = [e.t.source && 'source: ' + e.t.source, tt.target && 'target: ' + tt.target].filter(Boolean).join(' · ');
        log.append(li);
      }
      const logEl = dbg.log.length ? log : el('p', 'os-dbg-empty', { textContent: 'Interact with the slide: every trigger shows up here.' });
      if (typing && dbg.logEl) { dbg.logEl.replaceWith(logEl); dbg.logEl = logEl; return; } // editing a variable: keep its input (and focus)
      dbg.logEl = logEl;
      dbg.el.replaceChildren(head, el('label', '', { textContent: 'Slide' }), jump, el('h3', '', { textContent: 'Variables' }), vars,
        el('h3', '', { textContent: 'Trigger log' }), logEl,
        el('button', 'os-dbg-clear', { textContent: 'Clear log', onclick: () => { dbg.log = []; drawDebug(); } }));
    };
    const debugSoon = () => { if (dbg && !dbg.frame) dbg.frame = (G.requestAnimationFrame || setTimeout)(drawDebug); };
    if (dbg) {
      dbg.el.setAttribute('aria-label', 'Debugger');
      body.append(dbg.el);
      eng.trace = e => { dbg.log.unshift(e); if (dbg.log.length > 150) dbg.log.length = 150; debugSoon(); };
    }
    root.append(body, bar, live);

    let shownLayers = new Set(); // layers on screen at the last update: a newly shown one is announced and takes focus
    let backdrop = null, els = {}, media = [], embeds = [], hover = null, picked = null, sideMode = null, ccOn = !!c.captionsOn, rate = 1, volume = 1, captions = {};
    const B = (label, title, fn) => { const b = el('button', '', { textContent: label, title, onclick: fn }); b.setAttribute('aria-label', title); return b; };
    const range = (cls, props, label) => { const r = el('input', cls, Object.assign({ type: 'range' }, props)); r.setAttribute('aria-label', label); return r; };
    const menuB = B('☰', L.menu, () => toggle('menu'));
    const prev = B('◀', L.prev, () => eng.nav('prev'));
    const playB = B('❚❚', L.pause, () => { if (eng.playing) eng.pause(); else eng.play(); syncMedia(true); tick(); });
    const seek = range('os-seek', { min: 0, max: 0, step: 10, value: 0 }, L.seek);
    const time = el('span', 'os-time');
    const ccB = B('CC', L.captions, () => { ccOn = !ccOn; tick(); });
    const speed = el('select', 'os-speed');
    speed.setAttribute('aria-label', L.speed);
    for (const r of [0.5, 0.75, 1, 1.25, 1.5, 2]) speed.append(el('option', '', { value: r, textContent: r + '×', selected: r === 1 }));
    const vol = range('os-vol', { min: 0, max: 1, step: 0.05, value: 1 }, L.volume);
    const resB = B(L.resources, L.resources, () => toggle('res'));
    const gloB = B(L.glossary, L.glossary, () => toggle('glo'));
    const notesB = B(L.notes, L.notes, () => toggle('notes'));
    const textB = B('Aa', L.textView, () => toggle('text'));
    const dispB = B('⚙', L.display, () => toggle('display'));
    let textSize = 1;
    const revB = B('💬', L.review, () => toggle('review'));
    const credits = collectCredits(c), credB = B(L.credits, L.mediaCredits, () => toggle('credits'));
    const count = el('span', 'os-count'), next = B('▶', L.next, () => eng.nav('next'));
    const timer = el('span', 'os-timer', { hidden: true });
    timer.setAttribute('role', 'timer'); timer.setAttribute('aria-label', L.timeLeft);
    const moreB = B('+ ' + L.moreTime, L.moreTime, () => { eng.extendTime(); warned = false; live.textContent = L.timeAdded; tick(); });
    moreB.hidden = true;
    let warned = false;
    const logo = P.logo && el('img', 'os-logo', { src: P.logo, alt: P.logoAlt || '' });
    seek.oninput = () => { eng.seek(+seek.value); syncMedia(true); tick(); };
    speed.onchange = () => { rate = +speed.value; syncMedia(true); };
    vol.oninput = () => { volume = +vol.value; syncMedia(true); };
    bar.append(...[logo, c.menu !== false && menuB, prev, playB, seek, time, ccB, speed, vol,
      timer, moreB, (c.resources || []).length && resB, (c.glossary || []).length && gloB, credits.length && credB, c.textView !== false && textB, dispB, notesB, opts.review && revB, count, next].filter(Boolean));

    function fit() {
      let s = Math.min(wrap.clientWidth / W, wrap.clientHeight / H) || 1;
      if (P.size === 'actual') s = Math.min(1, s); // never larger than authored
      Object.assign(stage.style, { width: W + 'px', height: H + 'px', zoom: s });
    }

    function hasEvent(id, ev) {
      return [eng.slide, ...(eng.slide.layers || [])].some(s => (s.triggers || []).some(t => t.event === ev && t.source === id));
    }

    function build(o, parent, z, master) {
      const q = eng.slide.question;
      const dd = q && DD[q.type];
      const choice = !master && q && !dd && (q.choices || []).includes(o.id);
      const drag = !master && dd && (q.choices || []).includes(o.id);
      const target = !master && dd && (q.targets || []).includes(o.id);
      const embed = o.type === 'video' && embedUrl(o.src);
      const tag = { image: 'img', button: 'button', audio: 'audio', video: embed ? 'iframe' : 'video', input: o.multiline ? 'textarea' : 'input', slider: 'input', select: 'select', web: 'iframe', check: 'label', radio: 'label' }[o.type] || 'div';
      const e = el(tag, 'os-obj os-' + o.type);
      e.dataset.id = o.id;
      const bind = o.var || o.id;
      if (o.type === 'image') { e.src = o.src || ''; e.alt = o.decorative ? '' : o.alt || ''; }
      else if (o.alt) e.setAttribute('aria-label', o.alt);
      if (o.decorative || master) e.setAttribute('aria-hidden', 'true');
      // Headings for screen-reader navigation: o.heading (1–3), else the text that repeats the slide title.
      const lvl = +o.heading || (o.type === 'text' && eng.slide.title && !(eng.slide.objects || []).some(x => x.heading) && String(o.text || '').trim() === eng.slide.title.trim() ? 1 : 0);
      if (lvl && !o.decorative && !master) { e.setAttribute('role', 'heading'); e.setAttribute('aria-level', lvl); }
      if (o.textStyle) e.classList.add('os-ts-' + slug(o.textStyle));
      if (embed) {
        Object.assign(e, { src: o.sync ? embed + '?enablejsapi=1' : embed, title: o.alt || 'Video' });
        if (o.sync) embeds.push({ e, o, yt: /youtube/.test(embed), on: false }); // follows the slide timeline (play, pause, seek)
        e.setAttribute('allow', 'fullscreen; encrypted-media; picture-in-picture');
        e.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-presentation allow-popups');
      } else if (o.type === 'audio' || o.type === 'video') {
        Object.assign(e, { src: o.src || '', preload: 'auto', controls: !!o.controls, playsInline: true });
        e.onended = () => { eng.track('ended', o.id, o.alt || o.type, { position: e.currentTime }); eng.mediaEnd(o.id); };
        e.onplay = () => eng.track('played', o.id, o.alt || o.type, { position: e.currentTime });
        e.onpause = () => { if (!e.ended) eng.track('paused', o.id, o.alt || o.type, { position: e.currentTime }); };
        e.onloadedmetadata = () => { if (!o.controls && isFinite(e.duration)) { eng.mediaLength((+o.start || 0) + clipMs(o, e.duration * 1000)); tick(); } };
        if (o.captions) captions[o.id] = parseVtt(o.captions);
        media.push({ e, o });
      }
      if (o.type === 'input') {
        e.value = eng.vars[bind] == null ? '' : eng.vars[bind];
        e.placeholder = o.placeholder || '';
        e.onchange = () => eng.setVar(bind, e.value);
        if (!o.alt) e.setAttribute('aria-label', o.placeholder || 'Answer');
      }
      if (o.type === 'slider') {
        Object.assign(e, { type: 'range', min: o.min == null ? 0 : o.min, max: o.max == null ? 10 : o.max, step: o.step || 1 });
        e.value = eng.vars[bind] == null ? e.min : eng.vars[bind];
        e.oninput = () => eng.setVar(bind, +e.value);
        if (!o.alt) e.setAttribute('aria-label', o.text || 'Slider');
      }
      if (o.type === 'pano') panoSetup(e, o);
      if (o.type === 'check' || o.type === 'radio') { // a real checkbox / radio button bound to a variable (radio: o.group shares the variable)
        const inp = el('input', '', { type: o.type === 'check' ? 'checkbox' : 'radio', name: bind });
        inp.onchange = () => eng.setVar(bind, o.type === 'check' ? inp.checked : o.value == null ? o.text : o.value);
        e.append(inp, el('span', '', { textContent: eng.text(o.text || '') }));
      }
      if (o.type === 'dial') dialSetup(e, o, bind);
      if (o.type === 'web') { // YouTube, H5P, Google Forms…: a URL, or an HTML snippet
        const url = /^https?:\/\//i.test(String(o.url || '').trim()) ? String(o.url).trim() : null;
        e.title = o.title || o.alt || 'Embedded content';
        e.setAttribute('allow', 'fullscreen; autoplay; encrypted-media; picture-in-picture; clipboard-write');
        e.referrerPolicy = 'strict-origin-when-cross-origin';
        // A snippet runs in an opaque origin (no allow-same-origin, or it could reach the course); a URL is another site and needs its own origin.
        e.setAttribute('sandbox', 'allow-scripts allow-forms allow-popups allow-presentation' + (url && !o.html ? ' allow-same-origin' : ''));
        if (o.html) e.srcdoc = o.html; else if (url) e.src = url;
      }
      if (o.type === 'select') {
        e.append(el('option', '', { value: '', textContent: o.placeholder || '—' }), ...(o.options || []).map(v => el('option', '', { value: v, textContent: v })));
        e.value = eng.vars[bind] == null ? '' : eng.vars[bind];
        e.onchange = () => eng.setVar(bind, e.value);
        if (!o.alt) e.setAttribute('aria-label', o.text || 'Choose');
      }
      const clickable = !master && (choice || o.type === 'button' || o.group || hasEvent(o.id, 'click'));
      if (clickable) {
        if (o.type !== 'button') {
          e.tabIndex = 0;
          e.setAttribute('role', choice ? (MULTI[q.type] ? 'checkbox' : 'radio') : o.group ? 'radio' : 'button');
          e.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); eng.click(o.id); } };
        }
        e.onclick = () => eng.click(o.id);
        e.classList.add('os-click');
      }
      if (drag || (!master && !dd && o.draggable)) dragify(e, o, !drag);
      if (target) {
        e.tabIndex = 0;
        e.setAttribute('role', 'button');
        if (!o.alt) e.setAttribute('aria-label', 'Drop target: ' + (o.text || o.id));
        const dropHere = () => { if (picked) { const d = picked; picked = null; eng.drop(d, o.id); live.textContent = 'Placed'; } };
        e.onclick = dropHere;
        e.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); dropHere(); } };
      }
      if (!master) {
        if (hasEvent(o.id, 'dblclick')) e.ondblclick = ev => { ev.preventDefault(); eng.dblclick(o.id); };
        if (hasEvent(o.id, 'rightClick')) e.oncontextmenu = ev => { ev.preventDefault(); eng.rclick(o.id); };
        if (FORM[o.type] && hasEvent(o.id, 'focusLost')) e.addEventListener('blur', () => eng.blurred(o.id));
        if (hasEvent(o.id, 'hover')) { if (e.tabIndex < 0) e.tabIndex = 0; e.addEventListener('focus', () => eng.hover(o.id)); } // keyboard users get hover too
        e.onmouseenter = () => { hover = o.id; paint(o); if (hasEvent(o.id, 'hover')) eng.hover(o.id); };
        e.onmouseleave = () => { hover = null; paint(o); };
      }
      parent.appendChild(e);
      els[o.id] = { e, o, z, shown: null, master };
    }

    // 360° image (equirectangular): a WebGL sphere you can look around in (drag or arrow keys, up/down too); hotspots fire click
    // triggers. Falls back to a flat cylinder when WebGL or the image's origin does not allow it.
    function panoSetup(e, o) {
      e._yaw = +o.yaw || 0; e._pitch = +o.pitch || 0;
      if (!opts.render && o.sphere !== false) e._gl = sphereGl(e, o);
      e.addEventListener('os-pano-ready', () => panoDraw(e, o));
      e.tabIndex = 0;
      e.setAttribute('role', 'img');
      e.setAttribute('aria-roledescription', '360° image');
      e.setAttribute('aria-label', (o.alt || '360° image') + '. Arrow keys look around.');
      e._spots = (o.hotspots || []).map(hs => {
        const b = el('button', 'os-pano-spot', { textContent: '+', title: hs.label || '', onclick: ev => { ev.stopPropagation(); eng.hotspot(hs.id); } });
        b.setAttribute('aria-label', hs.label || 'Hotspot');
        e.append(b);
        return { hs, b };
      });
      const turn = (d, dp) => { e._yaw = (e._yaw + d + 360) % 360; if (e._gl) e._pitch = Math.max(-85, Math.min(85, e._pitch + (dp || 0))); panoDraw(e, o); };
      e.onkeydown = ev => {
        const k = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, 10], ArrowDown: [0, -10] }[ev.key];
        if (k) { ev.preventDefault(); turn(k[0], k[1]); }
      };
      e.onpointerdown = ev => {
        if (ev.target !== e && ev.target !== e._gl?.canvas) return;
        const z = parseFloat(stage.style.zoom) || 1, x0 = ev.clientX, cy0 = ev.clientY, y0 = e._yaw, p0 = e._pitch, W360 = o.w * 360 / (+o.fov || 90);
        try { e.setPointerCapture(ev.pointerId); } catch (x) { /* synthetic event */ }
        e.onpointermove = m => { e._yaw = y0; e._pitch = p0; turn(-((m.clientX - x0) / z) * 360 / W360, ((m.clientY - cy0) / z) * 360 / W360); };
        e.onpointerup = () => { e.onpointermove = e.onpointerup = null; };
      };
    }
    function panoDraw(e, o) {
      const fov = +o.fov || 90, W360 = o.w * 360 / fov, ih = W360 / 2, yaw = e._yaw;
      if (e._gl && e._gl.ok) {
        e.style.backgroundImage = 'none';
        e._gl.draw(yaw, e._pitch, fov);
        const f = Math.tan(fov * Math.PI / 360), asp = o.w / o.h, r = Math.PI / 180;
        for (const { hs, b } of e._spots) { // world direction -> view (undo yaw, then pitch) -> screen
          const hy = (+hs.yaw || 0) * r, hp = (+hs.pitch || 0) * r, Y = yaw * r, P = e._pitch * r;
          let x = Math.cos(hp) * Math.sin(hy), y = Math.sin(hp), z = Math.cos(hp) * Math.cos(hy);
          [x, z] = [x * Math.cos(Y) - z * Math.sin(Y), x * Math.sin(Y) + z * Math.cos(Y)];
          [y, z] = [y * Math.cos(P) - z * Math.sin(P), y * Math.sin(P) + z * Math.cos(P)];
          const sx = x / z / f, sy = y / z / f * asp;
          b.hidden = z <= 0 || Math.abs(sx) > 1 || Math.abs(sy) > 1;
          Object.assign(b.style, { left: o.w / 2 * (1 + sx) - 18 + 'px', top: o.h / 2 * (1 - sy) - 18 + 'px' });
        }
        return;
      }
      Object.assign(e.style, { backgroundImage: `url("${String(o.src || '').replace(/"/g, '%22')}")`, backgroundSize: `${W360}px ${ih}px`,
        backgroundPosition: `${o.w / 2 - (yaw / 360) * W360}px ${(o.h - ih) / 2}px`, backgroundRepeat: 'repeat-x' });
      for (const { hs, b } of e._spots) {
        const d = ((((+hs.yaw || 0) - yaw) % 360) + 540) % 360 - 180; // -180..180 from the view center
        b.hidden = Math.abs(d) > fov / 2;
        Object.assign(b.style, { left: o.w / 2 + (d / 360) * W360 - 18 + 'px', top: o.h / 2 - ((+hs.pitch || 0) / 180) * ih - 18 + 'px' });
      }
    }

    // Pointer drag plus a keyboard path (Enter to pick up, Enter on a target to drop). `free`: any o.draggable object,
    // which stays where it is dropped (arrow keys move it) and drives intersect triggers.
    function dragify(e, o, free) {
      e.tabIndex = 0;
      e.setAttribute('role', 'button');
      e.setAttribute('aria-label', (o.alt || o.text || 'Item') + (free ? '. Arrow keys move it.' : '. Press Enter to pick up, then Enter on a target.'));
      e.classList.add('os-drag');
      const ARROW = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] };
      if (free) e.onkeydown = ev => {
        const d = ARROW[ev.key];
        if (!d) return;
        ev.preventDefault(); ev.stopPropagation();
        const p = eng.posOf(o);
        eng.moveTo(o.id, p.x + d[0], p.y + d[1]);
      };
      else e.onkeydown = ev => {
        if (ev.key !== 'Enter' && ev.key !== ' ') return;
        ev.preventDefault(); ev.stopPropagation();
        if (eng.locked) return;
        picked = picked === o.id ? null : o.id;
        live.textContent = picked ? 'Picked up ' + (o.alt || o.text || o.id) : 'Released';
        eng.update();
      };
      e.onpointerdown = ev => {
        if (eng.locked && !free) return;
        ev.preventDefault();
        try { e.setPointerCapture(ev.pointerId); } catch (x) { /* synthetic event */ }
        // Screen px per slide px: the stage zoom times a lightbox panel's or a zoom region's scale.
        const z = (e.closest('.os-lightbox') || stage).getBoundingClientRect().width / W || 1, x0 = ev.clientX, y0 = ev.clientY, p = eng.posOf(o);
        e.style.transition = 'none';
        const at = m => [p.x + (m.clientX - x0) / z, p.y + (m.clientY - y0) / z];
        e.onpointermove = m => { const [x, y] = at(m); e.style.left = x + 'px'; e.style.top = y + 'px'; if (free) eng.probe(o.id, x, y); };
        e.onpointerup = m => {
          e.onpointermove = e.onpointerup = null;
          if (free) { const [x, y] = at(m); eng.moveTo(o.id, Math.round(x), Math.round(y)); return; }
          const cx = p.x + (m.clientX - x0) / z + o.w / 2, cy = p.y + (m.clientY - y0) / z + o.h / 2;
          const hit = (eng.slide.question.targets || []).map(id => eng.obj(id)).find(t => t && cx >= t.x && cx <= t.x + t.w && cy >= t.y && cy <= t.y + t.h);
          eng.drop(o.id, hit ? hit.id : null);
          eng.update();
        };
      };
    }

    // Motion along a drawn path: sample the SVG path, play it as translate offsets that end at 0 (the object's final left/top).
    function alongPath(e, p) {
      const NS = 'http://www.w3.org/2000/svg', svg = doc.createElementNS(NS, 'svg'), path = doc.createElementNS(NS, 'path');
      path.setAttribute('d', p.path); svg.append(path); svg.style.cssText = 'position:absolute;width:0;height:0;visibility:hidden';
      doc.body.append(svg);
      try {
        const len = path.getTotalLength(), end = path.getPointAtLength(len), n = 24, kf = [];
        let prev = path.getPointAtLength(0);
        for (let i = 0; i <= n; i++) {
          const pt = path.getPointAtLength(len * i / n), ahead = path.getPointAtLength(Math.min(len, len * i / n + 1)), back = i ? prev : pt;
          const ang = Math.atan2(ahead.y - back.y, ahead.x - back.x) * 180 / Math.PI;
          kf.push({ transform: `translate(${pt.x - end.x}px, ${pt.y - end.y}px)` + (p.orient ? ` rotate(${ang}deg)` : '') });
          prev = pt;
        }
        e.animate(kf, { duration: p.dur, easing: 'ease-in-out', composite: 'add' });
      } catch (x) { /* malformed path: the object just jumps to the end */ }
      svg.remove();
    }

    function paint(o) {
      const r = els[o.id], e = r.e, st = eng.state[o.id] || 'normal', states = o.states || {};
      const look = Object.assign({}, o.style, states[st] && states[st].style, hover === o.id && st !== 'disabled' && states.hover && states.hover.style);
      const p = eng.posOf(o);
      e.removeAttribute('style');
      Object.assign(e.style, css(look), geo(o, look), { left: p.x + 'px', top: p.y + 'px', width: o.w + 'px', height: o.h + 'px', zIndex: r.z });
      if (p.path) { e.style.transition = 'none'; if (r.motion !== p.seq) { r.motion = p.seq; if (!reduce && !opts.render) alongPath(e, p); } }
      else if (p.dur) e.style.transition = `left ${p.dur}ms ease-in-out, top ${p.dur}ms ease-in-out`;
      if (o.scroll) e.style.overflow = 'auto';
      e.hidden = r.shown === false;
      e.dataset.state = picked === o.id ? 'picked' : st;
      const role = e.getAttribute('role');
      if (role === 'radio' || role === 'checkbox') e.setAttribute('aria-checked', st === 'selected');
      if (o.type === 'pano') panoDraw(e, o);
      if (o.type === 'check' || o.type === 'radio') {
        const v = eng.vars[o.var || o.id], inp = e.firstChild;
        inp.checked = o.type === 'check' ? !!v : v != null && String(v) === String(o.value == null ? o.text : o.value);
        inp.disabled = st === 'disabled';
      }
      if (o.type === 'dial') dialDraw(e, o);
      if (o.type === 'image') { const src = (states[st] && states[st].src) || o.src || ''; if (e.getAttribute('src') !== src) e.src = src; } // e.g. character expressions as states
      if (!NO_TEXT[o.type]) { e.replaceChildren(...objBody(doc, o, states[st] && states[st].text, s => eng.text(s))); autofit(e, o); }
      if (o.type === 'button') e.disabled = st === 'disabled';
      if (FORM[o.type]) {
        const q = eng.slide.question;
        e.disabled = st === 'disabled' || !!(eng.locked && q && (q.input === o.id || (q.selects || []).includes(o.id)));
      }
    }

    // Per frame: timeline visibility, entrance/exit animations, seekbar, captions, media sync.
    // Dial: drag around the centre or use arrow keys; the value is stored in o.var (o.min…o.max, 270° sweep).
    const dialRange = o => [o.min == null ? 0 : +o.min, o.max == null ? 10 : +o.max, +o.step || 1];
    function dialSetup(e, o, bind) {
      const [min, max, step] = dialRange(o);
      e.tabIndex = 0; e.setAttribute('role', 'slider');
      e.setAttribute('aria-valuemin', min); e.setAttribute('aria-valuemax', max);
      if (!o.alt) e.setAttribute('aria-label', o.text || 'Dial');
      e.append(el('div', 'os-dial-knob'));
      const set = v => { eng.setVar(bind, Math.max(min, Math.min(max, Math.round(v / step) * step))); dialDraw(e, o); };
      const cur = () => (eng.vars[bind] == null ? min : +eng.vars[bind]);
      e.onkeydown = ev => {
        const d = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[ev.key];
        if (d) { ev.preventDefault(); set(cur() + d * step); } else if (ev.key === 'Home') set(min); else if (ev.key === 'End') set(max);
      };
      e.onpointerdown = ev => {
        try { e.setPointerCapture(ev.pointerId); } catch (x) { /* synthetic event */ }
        const at = m => { const b = e.getBoundingClientRect(), a = Math.atan2(m.clientX - (b.left + b.width / 2), -(m.clientY - (b.top + b.height / 2))) * 180 / Math.PI; set(min + (Math.max(-135, Math.min(135, a)) + 135) / 270 * (max - min)); };
        at(ev); e.onpointermove = at; e.onpointerup = () => { e.onpointermove = e.onpointerup = null; };
      };
    }
    function dialDraw(e, o) {
      const [min, max] = dialRange(o), v = eng.vars[o.var || o.id] == null ? min : +eng.vars[o.var || o.id];
      e.setAttribute('aria-valuenow', v);
      e.firstChild.style.transform = `rotate(${-135 + 270 * (v - min) / ((max - min) || 1)}deg)`;
    }

    // Zoom region (a timeline object): while it shows, the stage zooms to its rectangle; clipped so nothing outside leaks into the letterbox.
    let zoomed = null;
    function zoomTo(o) {
      const id = o ? o.id + o.x + o.y + o.w + o.h : null;
      if (id === zoomed) return;
      zoomed = id;
      stage.style.transition = reduce || opts.render ? '' : 'transform .6s ease-in-out, clip-path .6s ease-in-out';
      if (!o) { stage.style.transform = stage.style.clipPath = ''; return; }
      const k = Math.min(W / o.w, H / o.h), tx = -o.x * k + (W - o.w * k) / 2, ty = -o.y * k + (H - o.h * k) / 2;
      stage.style.transformOrigin = '0 0';
      stage.style.transform = `translate(${tx}px, ${ty}px) scale(${k})`;
      stage.style.clipPath = `inset(${o.y}px ${W - o.x - o.w}px ${H - o.y - o.h}px ${o.x}px)`;
    }

    function vis() {
      for (const id in els) {
        const r = els[id], o = r.o, show = eng.visible(o), a = o.anim || {}, dur = +a.dur || 500;
        if (opts.render) { r.e.hidden = !show; r.shown = show; autofit(r.e, o); poseAt(r, a, dur); continue; }
        if (show !== r.shown) {
          r.e.hidden = !show;
          autofit(r.e, o); // painted while hidden, so it could not measure then
          r.e.getAnimations().forEach(x => x.cancel());
          if (show && r.shown !== null && a.in && ANIM[a.in] && !reduce) r.e.animate(ANIM[a.in], { duration: dur, easing: 'ease-out' });
          if (show && r.shown === null && a.in && ANIM[a.in] && !reduce && (+o.start || 0) <= eng.t && eng.t < 50) r.e.animate(ANIM[a.in], { duration: dur, easing: 'ease-out' });
          r.shown = show; r.out = false;
        } else if (show && a.emph && EMPH[a.emph] && !r.emph && eng.t >= (+a.emphAt || 0) && !reduce && !opts.render) {
          r.emph = true; r.e.animate(EMPH[a.emph], { duration: dur, easing: 'ease-in-out', composite: 'add' });
        } else if (show && a.out && ANIM[a.out] && !r.out && o.end != null && o.end !== '' && eng.t >= +o.end - dur) {
          r.out = true;
          if (!reduce) r.e.animate(ANIM[a.out].slice().reverse(), { duration: dur, fill: 'forwards', easing: 'ease-in' });
        }
      }
      const z = Object.values(els).find(r => r.o.type === 'zoom' && r.shown);
      zoomTo(z && z.o);
    }

    // Render mode (video/handout export): put entrance/exit animations at exactly the current timeline time.
    function poseAt(r, a, dur) {
      const o = r.o, e = r.e;
      e.getAnimations().forEach(x => x.cancel());
      if (!r.shown) return;
      const sinceIn = eng.t - (+o.start || 0), hasEnd = o.end != null && o.end !== '';
      let kf = null, at = 0;
      if (a.in && ANIM[a.in] && sinceIn < dur) { kf = ANIM[a.in]; at = Math.max(0, sinceIn); }
      else if (a.out && ANIM[a.out] && hasEnd && eng.t >= +o.end - dur) { kf = ANIM[a.out].slice().reverse(); at = eng.t - (+o.end - dur); }
      if (!kf) return;
      const an = e.animate(kf, { duration: dur, fill: 'both', easing: 'ease-out' });
      an.pause();
      an.currentTime = at;
    }

    const fmt = ms => { const s = Math.floor(ms / 1000); return Math.floor(s / 60) + ':' + pad(s % 60); };
    function tick() {
      if (!eng.slide) return;
      vis();
      const D = eng.duration();
      seek.max = D; seek.value = eng.t; seek.disabled = !D || c.seek === 'none';
      time.textContent = D ? `${fmt(eng.t)} / ${fmt(D)}` : '';
      playB.disabled = !D;
      playB.textContent = eng.playing && D ? '❚❚' : '▶︎';
      playB.setAttribute('aria-label', eng.playing ? L.pause : L.play);
      ccB.hidden = !Object.keys(captions).length;
      const left = eng.timeLeft();
      timer.hidden = left == null;
      if (left != null) { timer.textContent = '⏱ ' + fmt(left + 999); timer.classList.toggle('low', left < 60000); }
      moreB.hidden = left == null || left >= 60000 || c.timeExtend === false;
      if (!moreB.hidden && !warned) { warned = true; live.textContent = L.timeWarn; } // announced once, with time to act
      if (left == null || left >= 60000) warned = false;
      ccB.setAttribute('aria-pressed', ccOn);
      let line = '';
      if (ccOn) for (const { o } of media) {
        const cs = captions[o.id], rr = els[o.id];
        if (!cs || !rr || !rr.shown) continue;
        const local = o.controls ? rr.e.currentTime * 1000 : eng.t - (+o.start || 0) + (+o.trimStart || 0), cue = cs.find(x => local >= x.a && local < x.b);
        if (cue) line = cue.text;
      }
      cc.textContent = line;
      cc.hidden = !line;
      syncMedia(false);
    }

    function syncMedia(force) {
      if (opts.render) return; // export seeks media itself (renderApi.frame)
      for (const m of embeds) { // YouTube / Vimeo players take commands by postMessage
        const r = els[m.o.id], at = (eng.t - (+m.o.start || 0)) / 1000, on = eng.playing && !!r && r.shown && at >= 0;
        const say = (yt, vm, arg) => { try { m.e.contentWindow.postMessage(JSON.stringify(m.yt ? { event: 'command', func: yt, args: arg == null ? [] : [arg, true] } : { method: vm, value: arg }), '*'); } catch (x) { /* not loaded yet */ } };
        if (force && at >= 0) say('seekTo', 'setCurrentTime', at + (+m.o.trimStart || 0) / 1000);
        if (on !== m.on) { m.on = on; say(on ? 'playVideo' : 'pauseVideo', on ? 'play' : 'pause'); }
      }
      for (const { e, o } of media) {
        const local = (eng.t - (+o.start || 0)) / 1000, r = els[o.id], len = e.duration ? clipMs(o, e.duration * 1000) / 1000 : Infinity, at = local + (+o.trimStart || 0) / 1000;
        e.volume = volume * gainAt(o, local * 1000, len * 1000); e.playbackRate = rate;
        if (o.controls || e.manual) continue;
        const on = eng.playing && r && r.shown && local >= 0 && local < len;
        if ((on || force) && local >= 0 && (force || Math.abs(e.currentTime - at) > 0.3)) { try { e.currentTime = at; } catch (x) { /* not seekable yet */ } }
        if (on && e.paused) { const pr = e.play(); if (pr && pr.catch) pr.catch(() => {}); } // autoplay may wait for a user gesture
        if (!on && !e.paused) e.pause();
      }
    }

    let last = 0;
    function loop(now) {
      const dt = last ? Math.min(now - last, 250) : 0;
      last = now;
      if (eng.playing) eng.advance(dt * rate);
      if (eng.slide) eng.checkTime();
      tick();
      G.requestAnimationFrame(loop);
    }

    // A newly shown layer (feedback, pop-up): its text goes to the live region, and focus moves to its first control when
    // the learner was working in the slide (focus in the stage or nowhere), so keyboard users land on "Continue".
    function announceLayer(id) {
      const lay = stage.querySelector(`[data-layer="${id}"]`), l = eng.layer(id);
      if (!lay || lay.hidden || !l) return;
      const text = [...lay.querySelectorAll('.os-obj')].filter(e => !e.hidden && !e.matches('button') && e.getAttribute('aria-hidden') !== 'true')
        .map(e => (e.getAttribute('aria-label') || e.textContent || '').trim()).filter(Boolean).join('. ');
      live.textContent = text || l.title || '';
      const ae = doc.activeElement;
      if (ae && ae !== doc.body && !stage.contains(ae)) return;
      const first = [...lay.querySelectorAll('button, .os-click, input, select, textarea, [tabindex="0"]')].find(e => !e.hidden && e.offsetParent);
      if (first) first.focus();
    }
    function toggle(mode) { sideMode = sideMode === mode ? null : mode; renderSide(); fit(); }
    function renderSide() {
      side.hidden = !sideMode;
      side.innerHTML = '';
      if (!sideMode) return;
      const titles = { menu: L.menu, res: L.resources, glo: L.glossary, notes: L.notes, review: L.review, credits: L.mediaCredits, text: L.textView, display: L.display };
      side.append(el('h2', '', { textContent: titles[sideMode] }));
      if (sideMode === 'menu') {
        const ol = el('ol');
        let scene;
        for (const s of eng.slides) {
          if (s.menu === false) continue;
          if (s.scene && s.scene !== scene) { scene = s.scene; ol.append(el('li', 'os-scene', { textContent: scene })); }
          const b = el('button', '', { textContent: s.menuTitle || s.title || s.id, disabled: !!c.menuLocked || (!!c.navRestrict && !eng.visited[s.id]), onclick: () => eng.goto(s.id) });
          if (s === eng.slide) b.setAttribute('aria-current', 'page');
          const li = el('li'); li.append(b); ol.append(li);
          if (+s.menuLevel) li.style.paddingInlineStart = 14 * +s.menuLevel + 'px'; // menu editor: nesting
        }
        side.append(ol);
      } else if (sideMode === 'res') {
        const ul = el('ul');
        for (const r of (c.resources || []).filter(r => !r.lang || !c.lang || r.lang === c.lang)) { const li = el('li'); li.append(el('a', '', { href: r.url, textContent: r.title || r.url, target: '_blank', rel: 'noopener' })); ul.append(li); }
        side.append(ul);
      } else if (sideMode === 'glo') {
        const dl = el('dl');
        for (const g of (c.glossary || []).slice().sort((a, b) => String(a.term).localeCompare(b.term))) dl.append(el('dt', '', { textContent: g.term }), el('dd', '', { textContent: g.def }));
        side.append(dl);
      } else if (sideMode === 'credits') {
        const ul = el('ul', 'os-credits');
        for (const cr of credits) {
          const li = el('li');
          li.append(cr.url ? el('a', '', { href: cr.url, textContent: creditText(cr), target: '_blank', rel: 'noopener' }) : doc.createTextNode(creditText(cr)));
          if (cr.licenseUrl) { li.append(' '); li.append(el('a', '', { href: cr.licenseUrl, textContent: '(license)', target: '_blank', rel: 'noopener' })); }
          ul.append(li);
        }
        side.append(ul);
      } else if (sideMode === 'notes') {
        side.append(el('div', 'os-notes', { textContent: eng.slide.notes || '' }));
      } else if (sideMode === 'review') renderReview();
      else if (sideMode === 'display') {
        const box = el('div', 'os-prefs');
        const check = (key, label) => {
          const i = el('input', '', { type: 'checkbox', checked: !!prefs[key], onchange: () => { prefs[key] = i.checked || undefined; savePrefs(); } });
          const l = el('label', ''); l.append(i, ' ' + label); return l;
        };
        const size = el('select', '', { onchange: () => { prefs.ccSize = size.value || undefined; savePrefs(); } });
        for (const [v, t] of [['', L.ccNormal], ['l', L.ccLarge], ['xl', L.ccXl]]) size.append(el('option', '', { value: v, textContent: t, selected: (prefs.ccSize || '') === v }));
        const sizeL = el('label', ''); sizeL.append(L.ccSize + ' ', size);
        box.append(check('contrast', L.highContrast), check('readable', L.readable), sizeL, check('ccSolid', L.ccSolid), check('motion', L.motion),
          el('p', 'os-prefs-note', { textContent: L.prefsNote }), el('button', '', { textContent: L.reset, onclick: () => { prefs = {}; savePrefs(); renderSide(); } }));
        side.append(box);
      }
      else if (sideMode === 'text') {
        // Text view: the slide's text in reading order, reflowing at any size (WCAG 1.4.4 / 1.4.10).
        const box = el('div', 'os-textview'), row = el('div', 'os-textview-size'), size = d => () => { textSize = Math.max(0.75, Math.min(3, textSize + d)); renderSide(); };
        row.append(B('A−', L.smaller, size(-0.25)), B('A+', L.bigger, size(0.25)));
        box.style.fontSize = textSize + 'em';
        const s = eng.slide;
        if (s.page) box.textContent = pageEl.textContent;
        else for (const r of Object.values(els)) {
          if (!r.shown || r.o.decorative || r.master) continue;
          const t = r.o.type === 'image' ? r.o.alt : r.o.type === 'audio' || r.o.type === 'video' ? r.o.transcript || parseVtt(r.o.captions).map(x => x.text).join(' ') : r.e.textContent;
          if (t && t.trim()) box.append(el(r.o.type === 'image' ? 'figure' : 'p', '', { textContent: t.trim() }));
        }
        side.append(row, box);
      }
    }

    // Review build: comments stay in this browser; the reviewer exports a JSON file for the author to import.
    function renderReview() {
      const key = 'openstory-review:' + c.id;
      let all = [];
      try { all = JSON.parse(G.localStorage.getItem(key)) || []; } catch (e) { /* storage blocked */ }
      const store = () => { try { G.localStorage.setItem(key, JSON.stringify(all)); } catch (e) { live.textContent = 'Could not save comment'; } };
      const name = el('input', '', { placeholder: 'Your name', value: (all[all.length - 1] || {}).name || '' });
      const text = el('textarea', '', { placeholder: 'Comment on this slide' });
      name.setAttribute('aria-label', 'Your name'); text.setAttribute('aria-label', 'Comment');
      const add = el('button', '', { textContent: 'Add comment', onclick: () => {
        if (!text.value.trim()) return;
        all.push({ slide: eng.slide.id, slideTitle: eng.slide.title, name: name.value, text: text.value.trim(), at: new Date().toISOString() });
        store(); renderSide();
      } });
      const exp = el('button', '', { textContent: `Export all (${all.length})`, onclick: () => {
        const a = el('a', '', { href: URL.createObjectURL(new Blob([JSON.stringify({ course: c.id, comments: all }, null, 2)], { type: 'application/json' })), download: `review-${c.id}.json` });
        a.click();
      } });
      const list = el('ul');
      for (const m of all.filter(x => x.slide === eng.slide.id)) list.append(el('li', '', { textContent: `${m.name || 'Anonymous'}: ${m.text}` }));
      side.append(name, text, add, list, exp);
    }

    const view = {
      slide() {
        const s = eng.slide;
        stage.hidden = !!s.page; pageEl.hidden = !s.page;
        if (s.page) {
          stage.innerHTML = ''; els = {}; media = []; embeds = []; captions = {}; backdrop = null;
          pageEl.replaceChildren(pageNodes(doc, s, x => eng.text(x), { answer: (id, picked) => eng.answerBlock(id, picked), answered: id => eng.answers[s.id + '.' + id] }));
          pageEl.scrollTop = 0;
          doc.title = (c.title || 'Course') + ' – ' + (s.title || '');
          live.textContent = s.title || '';
          if (sideMode) renderSide();
          view.update();
          return;
        }
        // Lightbox: a frozen copy of the base slide stays behind a dimmed backdrop; the lightbox slide renders in a panel.
        if (eng.lb && !backdrop) backdrop = { bg: stage.style.background, nodes: [...stage.childNodes].filter(n => !/^(IFRAME|AUDIO)$/.test(n.tagName)).map(n => n.cloneNode(true)) };
        if (!eng.lb) backdrop = null;
        stage.innerHTML = ''; els = {}; media = []; embeds = []; captions = {}; hover = null; picked = null; last = 0;
        const bg = s.background || (s.master && masterOf(s).background) || c.background || '#fff';
        let host = stage;
        if (backdrop) {
          const back = el('div', 'os-lb-back');
          back.inert = true; back.setAttribute('aria-hidden', 'true'); back.style.background = backdrop.bg;
          back.append(...backdrop.nodes.map(n => n.cloneNode(true)));
          host = el('div', 'os-lightbox');
          host.setAttribute('role', 'dialog'); host.setAttribute('aria-modal', 'true'); host.setAttribute('aria-label', s.title || '');
          Object.assign(host.style, { width: W + 'px', height: H + 'px', left: W * 0.1 + 'px', top: H * 0.1 + 'px', background: bg });
          const x = el('button', 'os-lb-close', { textContent: '✕', title: L.close, onclick: () => eng.closeLightbox() });
          x.setAttribute('aria-label', L.close);
          host.append(x);
          stage.append(back, host);
        } else stage.style.background = bg;
        stage.setAttribute('aria-label', s.title || '');
        const m = s.master && masterOf(s);
        (m ? m.objects || [] : []).forEach((o, i) => build(o, host, i, true));
        const base = s.objects || [], order = (s.focusOrder || []).map(id => base.find(o => o.id === id)).filter(Boolean);
        for (const o of order.concat(base.filter(o => !order.includes(o)))) build(o, host, 100 + base.indexOf(o));
        (s.layers || []).forEach((l, li) => {
          const lay = el('div', 'os-layer');
          lay.dataset.layer = l.id;
          host.appendChild(lay);
          const lo = l.objects || [], ord = (l.focusOrder || []).map(id => lo.find(o => o.id === id)).filter(Boolean);
          for (const o of ord.concat(lo.filter(o => !ord.includes(o)))) build(o, lay, 1000 + li * 100 + lo.indexOf(o));
        });
        const tr = s.transition && TRANS[s.transition.type || s.transition];
        if (tr && !reduce && !opts.render) host.animate(tr, { duration: +s.transition.dur || 500, easing: 'ease-out' });
        doc.title = (c.title || 'Course') + ' – ' + (s.title || '');
        live.textContent = s.title || '';
        if (sideMode) renderSide();
        view.update();
        const ae = doc.activeElement;
        if (ae && ae !== doc.body && (stage.contains(ae) || bar.contains(ae) || !root.contains(ae))) {
          const first = stage.querySelector('.os-click:not([hidden]), button:not([hidden]), input, select, textarea, [tabindex="0"]');
          if (first) first.focus();
        }
      },
      update() {
        const s = eng.slide, i = eng.index();
        if (!s) return;
        for (const l of s.layers || []) { const lay = stage.querySelector(`[data-layer="${l.id}"]`); if (lay) lay.hidden = !eng.layers.includes(l.id); }
        // A layer that blocks the slide below also takes it out of the keyboard and screen-reader order.
        const block = eng.layers.some(id => (eng.layer(id) || {}).preventBaseClick);
        for (const id in els) if (!els[id].e.closest('.os-layer')) els[id].e.inert = block;
        const fresh = eng.layers.filter(id => !shownLayers.has(id));
        shownLayers = new Set(eng.layers);
        if (fresh.length && !opts.render) G.setTimeout(() => announceLayer(fresh[fresh.length - 1]), 0); // after painting: hidden objects settle
        bar.hidden = !!opts.render || c.nav === false || s.nav === false;
        prev.disabled = i <= 0;
        next.disabled = (!eng.review && i >= eng.slides.length - 1) || !!s.lockNext;
        count.textContent = `${i + 1} / ${eng.slides.length}`;
        notesB.hidden = !s.notes;
        debugSoon();
        fit(); // after the bar settles, before painting: autofit measures text at the stage's zoom
        for (const id in els) { if (els[id].shown === null) els[id].shown = eng.visible(els[id].o); paint(els[id].o); }
        tick();
        if (sideMode === 'text') renderSide(); // needs painted text
      },
      media(id, cmd) {
        const m = media.find(x => x.o.id === id);
        if (!m) return;
        m.e.manual = true;
        if (cmd === 'play') { const pr = m.e.play(); if (pr && pr.catch) pr.catch(() => {}); } else m.e.pause();
        if (cmd === 'stop') { try { m.e.currentTime = (+m.o.trimStart || 0) / 1000; } catch (x) { /* not seekable yet */ } }
      },
      // Printable completion certificate over the player (print CSS hides everything else).
      // Player settings from triggers and the PlayerVolume / CaptionsOn / PlaybackSpeed built-ins.
      playerSet(what, v) {
        if (what === 'volume') { volume = Math.max(0, Math.min(1, +v)); vol.value = volume; }
        if (what === 'captions') ccOn = v === 'toggle' ? !ccOn : v === 'on' || v === 'true';
        if (what === 'speed') { rate = +v || 1; speed.value = rate; }
        syncMedia(true); tick();
      },
      playerState: () => ({ volume, captions: ccOn, speed: rate }),
      // Emphasis on an object that is already showing (also on the timeline: anim.emph at anim.emphAt).
      emphasis(id, type, dur) { const r = els[id]; if (r && !reduce && EMPH[type]) r.e.animate(EMPH[type], { duration: dur, easing: 'ease-in-out', composite: 'add' }); },
      // Printable summary of answered questions (trigger "Print results").
      printResults(rows) {
        const box = el('div', 'os-cert os-results'), card = el('div', 'os-cert-card'), row = el('div', 'os-cert-actions'), tbl = el('table', 'os-res-table');
        box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', c.title || 'Results');
        for (const x of rows) { const tr = el('tr'); tr.append(el('td', '', { textContent: x.ok === true ? '✔' : x.ok === false ? '✘' : '•' }), el('td', '', { textContent: x.title }), el('td', '', { textContent: x.answer })); tbl.append(tr); }
        card.append(el('h1', '', { textContent: c.title || 'Results' }), el('p', 'os-cert-body', { textContent: `${eng.v('LearnerName') || ''} · ${eng.v('Date')} · ${eng.vars.ScorePercent != null ? eng.vars.ScorePercent + '%' : ''}`.replace(/^ · /, '') }), tbl);
        const close = el('button', '', { textContent: L.close, onclick: () => box.remove() });
        row.append(el('button', '', { textContent: L.print, onclick: () => G.print() }), close);
        box.append(card, row); root.append(box); close.focus();
      },
      certificate(cert) {
        const box = el('div', 'os-cert'), card = el('div', 'os-cert-card'), row = el('div', 'os-cert-actions');
        box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', cert.title);
        if (P.logo) card.append(el('img', 'os-cert-logo', { src: P.logo, alt: P.logoAlt || '' }));
        card.append(el('h1', '', { textContent: cert.title }), el('p', 'os-cert-course', { textContent: cert.course }), el('p', 'os-cert-body', { textContent: cert.body }));
        const close = el('button', '', { textContent: L.close, onclick: () => box.remove() });
        row.append(el('button', '', { textContent: L.print, onclick: () => G.print() }), close);
        box.append(card, row);
        root.append(box);
        close.focus();
      },
      askResume(go) {
        const box = el('div', 'os-ask'), row = el('div');
        box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', L.resumeTitle);
        const answer = yes => () => { box.remove(); go(yes); };
        const yes = el('button', '', { textContent: L.resumeYes, onclick: answer(true) });
        row.append(yes, el('button', '', { textContent: L.resumeNo, onclick: answer(false) }));
        box.append(el('p', '', { textContent: L.resumeTitle }), row);
        wrap.append(box);
        yes.focus();
      },
      open: url => G.open(url, '_blank', 'noopener'),
      exit: () => {
        if (eng.lms.returnURL) { G.location.href = eng.lms.returnURL; return; } // cmi5 (after terminated) and LTI: back to the LMS
        try { G.close(); } catch (e) { /* not a popup */ }
      },
    };
    const masterOf = s => (c.masters || []).find(m => m.id === s.master);
    eng.view = view;
    G.addEventListener('resize', () => view.update());
    if (doc.fonts) doc.fonts.addEventListener('loadingdone', () => view.update()); // web fonts change text metrics (autofit)
    doc.addEventListener('keydown', ev => {
      if (ev.key === 'Escape' && eng.lb) { eng.closeLightbox(); return; }
      if (/INPUT|TEXTAREA|SELECT/.test(ev.target.tagName) || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      if (eng.slide) eng.key(ev.key);
    });
    if (opts.render) {
      bar.hidden = true;
      // Two frames normally (~33 ms); a hidden or unpainted window gives few or no animation frames, so a timer goes on
      // after 50 ms instead of stalling a video export (the frame is read from styles, which seek has already set).
      const raf2 = () => new Promise(r => { const t = setTimeout(r, 50); G.requestAnimationFrame(() => G.requestAnimationFrame(() => { clearTimeout(t); r(); })); });
      const settle = (e, ev) => new Promise(r => { const t = setTimeout(r, 1500); e.addEventListener(ev, () => { clearTimeout(t); r(); }, { once: true }); });
      const ready = () => Promise.all(media.map(({ e }) => (e.readyState >= 1 || !e.getAttribute('src') ? null : settle(e, 'loadedmetadata'))));
      // Driven by the exporter: goto a slide, then pose any timeline time and wait for the frame to paint.
      view.renderApi = {
        async plan() {
          const out = [];
          for (const s of eng.slides) {
            eng.goto(s.id);
            await ready();
            for (const { e, o } of media) if (!o.controls && isFinite(e.duration)) eng.mediaLength((+o.start || 0) + clipMs(o, e.duration * 1000));
            out.push({ id: s.id, title: s.title || '', dur: eng.duration(),
              media: media.map(({ e, o }) => ({ src: e.getAttribute('src'), start: +o.start || 0, type: o.type,
                trimStart: +o.trimStart || 0, trimEnd: +o.trimEnd || 0, volume: o.volume == null || o.volume === '' ? 1 : +o.volume, fadeIn: +o.fadeIn || 0, fadeOut: +o.fadeOut || 0 })).filter(m => m.src) });
          }
          return out;
        },
        async goto(i) { eng.goto(eng.slides[i].id); await ready(); eng.pause(); },
        async frame(t) {
          eng.seek(t);
          view.update();
          await Promise.all(media.filter(m => m.o.type === 'video').map(({ e, o }) => {
            const local = Math.max(0, (t - (+o.start || 0)) / 1000) + (+o.trimStart || 0) / 1000;
            if (Math.abs(e.currentTime - local) < 0.001) return null;
            const done = settle(e, 'seeked');
            e.currentTime = local;
            return done;
          }));
          await raf2();
        },
      };
      return view;
    }
    if (G.requestAnimationFrame) G.requestAnimationFrame(loop);
    return view;
  }

  const NO_LMS = { kind: 'none', init: () => true, resume: () => ({}), save() {}, score() {}, result() {}, complete() {}, interaction() {}, finish() {} };

  // cfg.lms 'none' = previews: no LMS and no saved progress, so every preview starts clean. cfg.start: open on that slide.
  function boot() {
    const cfg = G.OPENSTORY;
    const render = /[?&]render=1(&|$)/.test(G.location.search);
    const lms = render || cfg.lms === 'none' ? NO_LMS : makeLms(cfg.lms, G, cfg.course.id, { status12: cfg.course.scorm12Status });
    const eng = new Engine(cfg.course, lms);
    const view = mount(G.document.getElementById('os-root'), eng, { review: cfg.review, render, debug: cfg.debug });
    if (cfg.start) { const go = eng.start.bind(eng); eng.start = () => { go(); if (eng.find(cfg.start)) eng.goto(cfg.start); }; }
    if (render) { eng.start(); eng.pause(); G.OpenStory.current = eng; G.__render = view.renderApi; return; }
    let done = false;
    const end = () => { if (!done) { done = true; eng.leaveSlide(); eng.persist(); lms.finish(); } };
    G.addEventListener('pagehide', end);
    G.addEventListener('beforeunload', end);
    G.GetPlayer = () => eng.api(); // familiar entry point for authors' JavaScript
    Promise.resolve(lms.ready).then(() => { eng.start(); G.OpenStory.current = eng; });
  }

  G.OpenStory = { Engine, makeLms, findApi, scormLms, xapiLms, aiccLms, ltiLms, localLms, mount, boot, timespan, parseVtt, fmtResponse, SURVEY, DD, packState, unpackState, pathEnd,
    richPlain, richNodes, SHAPES, shapePath, objBody, geo, fx, latexToMathml, chartSvg, textStyleCss, autofit, fontCss, LABELS, LABELS_KO, clipMs, gainAt, pageNodes };
  if (G.document && G.OPENSTORY) {
    if (G.document.readyState === 'loading') G.document.addEventListener('DOMContentLoaded', boot);
    else boot();
  }
})();
