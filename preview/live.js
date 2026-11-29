import * as THREE from "three";
import {GLTFLoader} from "./vendor/loaders/GLTFLoader.js";
import {loadHastArm} from "./hast-arm.js";

const canvas = document.querySelector("canvas");
const caption = document.querySelector("#caption");
const modeBadge = document.querySelector("#mode-badge");
const ttsBadge = document.querySelector("#tts-badge");
const llmBadge = document.querySelector("#llm-badge");
const lessonTitle = document.querySelector("#lesson-title");
const nextTitle = document.querySelector("#next-title");
const statusDetail = document.querySelector("#status-detail");
const chatBox = document.querySelector("#chat");
const form = document.querySelector("#danmaku-form");
const input = document.querySelector("#danmaku");
const startGate = document.querySelector("#start-gate");

const renderer = new THREE.WebGLRenderer({canvas, antialias: true, alpha: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
renderer.setClearColor(0x000000, 0);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.94;
if (THREE.SRGBColorSpace) renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(28, 16 / 9, .01, 20);
camera.position.set(.01, .76, 1.62);
camera.lookAt(.01, .62, 0);

// Lighting matches the starry-study painting: warm lanterns at left, cooler window/starlight at right.
const hemi = new THREE.HemisphereLight(0x9aadd0, 0x5a3d2c, 0.38);
scene.add(hemi);
const key = new THREE.DirectionalLight(0xffd09a, 1.52);
key.position.set(-1.35, 1.08, 0.9);
key.target.position.set(0.02, 0.35, 0);
scene.add(key);
scene.add(key.target);
key.castShadow = true;
key.shadow.mapSize.set(1024, 1024);
key.shadow.camera.near = 0.2;
key.shadow.camera.far = 7;
key.shadow.camera.left = -1.6;
key.shadow.camera.right = 1.6;
key.shadow.camera.top = 2.0;
key.shadow.camera.bottom = -0.4;
key.shadow.bias = -0.00025;
key.shadow.normalBias = 0.02;
key.shadow.radius = 5;
const lamp = new THREE.PointLight(0xffc07a, 0.82, 5.0, 1.6);
lamp.position.set(-1.2, 0.45, 0.55);
scene.add(lamp);
const windowFill = new THREE.DirectionalLight(0x8ea6d8, 0.46);
windowFill.position.set(1.7, 1.25, -0.3);
windowFill.target.position.set(0.02, 0.45, 0);
scene.add(windowFill);
scene.add(windowFill.target);
const rim = new THREE.DirectionalLight(0xb7c7f0, 0.38);
rim.position.set(0.9, 1.45, -1.55);
rim.target.position.set(0.02, 0.55, 0);
scene.add(rim);
scene.add(rim.target);
const front = new THREE.DirectionalLight(0xffe4c4, 0.58);
front.position.set(-0.22, 0.78, 2.05);
scene.add(front);

function makeGroundTint() {
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d");
  const grad = g.createRadialGradient(256, 256, 20, 256, 256, 250);
  grad.addColorStop(0, "rgba(58, 38, 28, 0.28)");
  grad.addColorStop(0.35, "rgba(52, 36, 32, 0.14)");
  grad.addColorStop(0.7, "rgba(40, 32, 40, 0.05)");
  grad.addColorStop(1, "rgba(0, 0, 0, 0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, 512, 512);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace || tex.colorSpace;
  const mat = new THREE.MeshBasicMaterial({
    map: tex, transparent: true, depthWrite: false, opacity: 1,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 2.8), mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.renderOrder = 1;
  return mesh;
}

const ground = new THREE.Group();
ground.name = "lumen-ground";
const groundTint = makeGroundTint();
const shadowFloor = new THREE.Mesh(
  new THREE.PlaneGeometry(6, 6),
  new THREE.ShadowMaterial({ opacity: 0.38, color: 0x1a100c, transparent: true, depthWrite: false }),
);
shadowFloor.rotation.x = -Math.PI / 2;
shadowFloor.receiveShadow = true;
shadowFloor.renderOrder = 2;
const contactShadow = new THREE.Mesh(
  new THREE.CircleGeometry(1, 48),
  new THREE.MeshBasicMaterial({
    color: 0x140e0a, transparent: true, opacity: 0.34, depthWrite: false,
  }),
);
contactShadow.rotation.x = -Math.PI / 2;
contactShadow.renderOrder = 3;
ground.add(groundTint, shadowFloor, contactShadow);
ground.visible = false;
scene.add(ground);
window.__lumenGround = ground;

function placeGround(footY, footZ) {
  ground.position.set(0, footY + 0.001, footZ);
  ground.visible = true;
  updateContactShadow(0);
}

function updateContactShadow(lift) {
  const flatten = THREE.MathUtils.clamp(1 - lift / 0.13, 0.22, 1);
  contactShadow.position.set(avatarPivot.position.x, 0.0015, 0);
  groundTint.position.set(avatarPivot.position.x * 0.35, 0, 0);
  contactShadow.scale.set(0.22 * (0.45 + 0.55 * flatten), 0.13 * (0.4 + 0.6 * flatten), 1);
  contactShadow.material.opacity = 0.36 * flatten;
  shadowFloor.material.opacity = 0.18 + 0.22 * flatten;
}


const meshes = [];
const avatarPivot = new THREE.Group();
scene.add(avatarPivot);
const bones = new Map();
let hastPreview;
const targets = {};
let ctx, analyser, samples, source, active, last = 0, start = 0;
let jaw = 0, smile = 0, brow = 0;
let running = false, busy = false, fallbackMouth = false;
const seenChat = new Set();
const actionDurations = {baton: 2.25, spin: 2.65, yawn: 2.6, jump: 0.9, dance: 2.5, bow: 1.7, walk_left: 2.0, walk_right: 2.0, close_eyes: 1.8, sleep: 2.8, wave: 1.8, shake: 1.6, nod: 1.4};
let gestureStart = 0;
let walkX = 0;
const demoMode = new URLSearchParams(location.search).has("demo");
const mouthDemo = new URLSearchParams(location.search).has("mouthdemo");
if (mouthDemo) {
  document.documentElement.classList.add("demo-record");
  if (startGate) startGate.hidden = true;
  camera.position.set(.02, .73, .88);
  camera.lookAt(.02, .68, .02);
  camera.fov = 30;
  camera.updateProjectionMatrix();
}
if (demoMode) {
  document.documentElement.classList.add("demo-record");
  if (startGate) startGate.hidden = true;
}
const smoothStep = value => {
  const t = THREE.MathUtils.clamp(value, 0, 1);
  return t * t * (3 - 2 * t);
};

function script(line, extra) {
  const raw = String(line || "");
  const prefix = raw.match(/^[（(]([^）)]*)[）)]/);
  const text = raw.slice(prefix?.[0].length || 0).trim();
  const cue = [prefix?.[1] || "", text, extra || ""].join(" ");
  const gesture = /教鞭|挥棒|（教鞭）/.test(cue) ? "baton"
    : /转圈|转一圈|转个圈|原地转|转身一周|（转圈）/.test(cue) ? "spin"
    : /睡觉|睡着|（睡觉）/.test(cue) ? "sleep"
    : /哈欠|（哈欠）/.test(cue) ? "yawn"
    : /跳个舞|跳支舞|跳舞|舞一下|（跳舞）/.test(cue) ? "dance"
    : /跳一下|跳一跳|跳跃|跳起来|蹦一下|（跳）|^跳$/.test(cue) ? "jump"
    : /闭眼|闭上眼|（闭眼）/.test(cue) ? "close_eyes"
    : /低头|低一下头|（低头）/.test(cue) ? "bow"
    : /往左走|向左走|往左边走|向左边走|走左边|（向左走）/.test(cue) ? "walk_left"
    : /往右走|向右走|往右边走|向右边走|走右边|（向右走）/.test(cue) ? "walk_right"
    : /挥手|招手|欢迎|再见|大家好/.test(cue) ? "wave"
    : /摇头|摇一下头|不对/.test(cue) ? "shake"
    : /点头|点一下头|没错|同意/.test(cue) ? "nod"
    : /讲解|这里|首先|重点/.test(cue) ? "explain"
    : "idle";
  return {
    text,
    gesture,
    smile: /微笑|欢迎|谢谢|大家好/.test(cue),
    brow: /挑眉|惊讶|真的|哦？/.test(cue),
    blink: /眨眼/.test(cue) && !/闭眼|睡觉/.test(cue),
  };
}

function shape(name, value) {
  for (const mesh of meshes) {
    const index = mesh.morphTargetDictionary?.[name];
    if (index !== undefined) mesh.morphTargetInfluences[index] = value;
  }
}
window.__lumenShape = shape;
window.__lumenMeshes = meshes;
window.__lumenMouthInfo = () => meshes.map(mesh => ({
  name: mesh.name,
  type: mesh.type,
  morphs: mesh.morphTargetInfluences?.length || 0,
  dict: mesh.morphTargetDictionary || null,
  mouth_a: mesh.morphTargetDictionary && mesh.morphTargetDictionary.mouth_a,
  mouth_a_value: (mesh.morphTargetDictionary && mesh.morphTargetInfluences)
    ? mesh.morphTargetInfluences[mesh.morphTargetDictionary.mouth_a]
    : null,
  morphTargetsFlag: Array.isArray(mesh.material)
    ? mesh.material.map(m => m && m.morphTargets)
    : (mesh.material && mesh.material.morphTargets),
}));


function pose(name, axis, angle, dt) {
  const bone = bones.get(name);
  if (!bone) return;
  const id = name + axis;
  targets[id] = THREE.MathUtils.damp(targets[id] || 0, angle, 12, dt);
  bone.rotation[axis] = bone.userData.rest[axis] + targets[id];
}

function animate(now) {
  const dt = Math.min(.1, (now - last) / 1000);
  last = now;
  const t = (ctx ? ctx.currentTime : now / 1000) - gestureStart;
  const wave = active?.gesture === "wave";
  const nod = active?.gesture === "nod";
  const explain = active?.gesture === "explain";
  const jump = active?.gesture === "jump";
  const dance = active?.gesture === "dance";
  const bow = active?.gesture === "bow" ? smoothStep(t / .32) * (1 - smoothStep((t - 1.05) / .35)) : 0;
  const closeEyes = active?.gesture === "close_eyes";
  const sleep = active?.gesture === "sleep";
  const baton = active?.gesture === "baton" ? smoothStep(t / .42) * (1 - smoothStep((t - 1.64) / .50)) : 0;
  const yawn = active?.gesture === "yawn" ? smoothStep((t - .48) / .65) * (1 - smoothStep((t - 1.55) / .76)) : 0;
  const spin = active?.gesture === "spin" ? smoothStep((t - .17) / 2.2) : 0;
  const sweep = baton * Math.sin((t - .25) * 5.9);
  const walkTarget = active?.gesture === "walk_left" ? -.2 : active?.gesture === "walk_right" ? .2 : walkX;
  walkX = THREE.MathUtils.damp(walkX, walkTarget, 3.2, dt);
  avatarPivot.position.x = walkX;
  avatarPivot.rotation.y = spin * Math.PI * 2 + (dance ? .22 * Math.sin(t * 5) : 0);
  let rms = 0;
  if (active && source && source.buffer && !fallbackMouth) {
    const elapsed = Math.max(0, (ctx ? ctx.currentTime : 0) - start);
    const data = source.buffer.getChannelData(0);
    const rate = source.buffer.sampleRate;
    const center = Math.floor(elapsed * rate);
    const width = Math.max(1, Math.floor(0.02 * rate));
    let sum = 0, count = 0;
    const lo = Math.max(0, center - width);
    const hi = Math.min(data.length, center + width);
    for (let i = lo; i < hi; i++) { sum += data[i] * data[i]; count++; }
    rms = count ? Math.sqrt(sum / count) : 0;
  } else if (active && source && analyser && !fallbackMouth) {
    analyser.getFloatTimeDomainData(samples);
    for (const x of samples) rms += x * x;
    rms = Math.sqrt(rms / samples.length);
  } else if (active && fallbackMouth) {
    const pulse = Math.max(0, Math.sin(t * 11) * (0.55 + 0.45 * Math.sin(t * 3.4)));
    rms = 0.03 + 0.05 * pulse;
  }
  jaw = THREE.MathUtils.damp(jaw, Math.min(.94, Math.max(0, (rms - .012) * 8)), rms > .015 ? 26 : 16, dt);
  window.__lumenRms = rms;
  window.__lumenJaw = jaw;
  smile = THREE.MathUtils.damp(smile, active?.smile ? .65 : 0, 9, dt);
  brow = THREE.MathUtils.damp(brow, active?.brow ? .7 : 0, 9, dt);
  const blinkPulse = phase => Math.abs(phase) < .115 ? Math.cos(phase * Math.PI / .23) ** 2 : 0;
  shape("mouth_a", window.__forceMouth ?? Math.max(jaw, .91 * yawn));
  shape("mouth_smile_1", smile * (1 - yawn));
  shape("eyebrow_up_L", brow);
  shape("eyebrow_up_R", brow * .65);
  shape("eye_close", Math.max(
    closeEyes || sleep ? 1 : 0,
    .82 * yawn,
    blinkPulse((now / 1000) % 3.83 - .45),
    active?.blink ? blinkPulse(t - .32) : 0,
  ));
  pose("Head", "x", (nod ? .13 * Math.sin(4 * t) : 0) + .32 * bow + (sleep ? .22 : 0) - .14 * yawn, dt);
  pose("Head", "y", active?.gesture === "shake" ? .20 * Math.sin(4.2 * t) : .035 * Math.sin(now / 1600), dt);
  pose("Spine02", "x", .18 * bow + (sleep ? .08 : 0), dt);
  pose("Spine02", "z", .017 * Math.sin(now / 1700) + (explain ? .045 : 0) + .07 * sweep + (dance ? .08 * Math.sin(t * 6) : 0), dt);
  pose("R_Upperarm", "z", (wave ? .38 : explain ? .19 : dance ? .32 + .2 * Math.sin(t * 7) : 0) + .27 * baton + .23 * sweep, dt);
  pose("R_Forearm", "x", (wave ? -.50 : explain ? -.27 : dance ? -.4 : 0) - .30 * baton + .17 * sweep, dt);
  pose("R_Hand", "z", (wave ? .28 * Math.sin(6 * t) : dance ? .25 * Math.sin(t * 8) : 0) + .29 * sweep, dt);
  pose("L_Upperarm", "z", dance ? -(.28 + .18 * Math.sin(t * 7 + 1)) : 0, dt);
  const hip = bones.get("Hip");
  if (hip && hip.userData.restPos) {
    // Hip position is in the armature's local space (Armature scale 0.01), so convert
    // the world-space hop heights (metres) to local units or the jump is invisible.
    const hipScale = hip.parent ? hip.parent.getWorldScale(new THREE.Vector3()).y || 1 : 1;
    const hop = jump && t >= 0 && t < 0.85 ? Math.sin((t / 0.85) * Math.PI) * 0.12 : 0;
    const danceHop = dance ? Math.abs(Math.sin(t * 8)) * 0.04 : 0;
    hip.position.y = hip.userData.restPos.y + (hop + danceHop) / hipScale;
    window.__lumenHop = hop + danceHop;
  } else {
    window.__lumenHop = 0;
  }
  if (ground.visible) updateContactShadow(window.__lumenHop || 0);
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (renderer.domElement.width !== Math.floor(w * renderer.getPixelRatio()) ||
      renderer.domElement.height !== Math.floor(h * renderer.getPixelRatio())) {
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  if (hastPreview) {
    const elapsed = (now - hastPreview.start) / 1000;
    hastPreview.arm.sample(hastPreview.action, elapsed);
    if (elapsed >= hastPreview.arm.duration(hastPreview.action)) {
      hastPreview = null;
      caption.textContent = "右臂已回到待机";
    }
  }
  renderer.render(scene, camera);
  if (window.__demoPaint) window.__demoPaint();
  requestAnimationFrame(animate);
}

function renderChat(items) {
  let added = false;
  for (const item of items || []) {
    if (seenChat.has(item.id)) continue;
    seenChat.add(item.id);
    const row = document.createElement("div");
    row.className = "msg " + (item.role || "");
    if (item.role === "system") {
      row.textContent = item.text;
    } else {
      const who = document.createElement("span");
      who.className = "who";
      who.textContent = (item.name || (item.role === "host" ? "卡米拉" : "观众")) + "：";
      row.append(who, document.createTextNode(item.text || ""));
    }
    chatBox.append(row);
    added = true;
  }
  if (added) chatBox.scrollTop = chatBox.scrollHeight;
}

function setBadge(el, on, text) {
  el.textContent = text;
  el.classList.toggle("on", on);
  el.classList.toggle("off", !on);
}

async function refreshState() {
  try {
    const res = await fetch("/api/live/state");
    if (!res.ok) throw new Error("状态接口不可用");
    const data = await res.json();
    modeBadge.textContent = data.status_label || "等待";
    lessonTitle.textContent = data.lesson_title || "Unity 技术美术";
    nextTitle.textContent = data.next_title || "—";
    const tts = data.tts || {};
    const llm = data.llm || {};
    setBadge(ttsBadge, !!tts.ready, tts.ready ? "语音已接通" : "语音暂不可用");
    setBadge(llmBadge, !!llm.ready, llm.ready ? (llm.detail || "本地模型回复") : "预设回复");
    statusDetail.textContent = [tts.detail, llm.detail].filter(Boolean).join("  ·  ");
    renderChat(data.chat);
    return data;
  } catch (error) {
    statusDetail.textContent = "无法连接到本地直播服务。";
    return null;
  }
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function ensureAudio() {
  if (!ctx) {
    ctx = new AudioContext();
    analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    samples = new Float32Array(1024);
    analyser.connect(ctx.destination);
  }
  await ctx.resume();
}

function estimatedDuration(text) {
  const count = (text || "").replace(/\s/g, "").length;
  return Math.min(12, Math.max(2.2, 0.22 * count + 0.7));
}


// Spoken "TA" must be two English letters (Technical Artist), never the Chinese pronoun 他.
function speakForTts(text) {
  let s = String(text || "");
  s = s.replace(/Unity\s*TA/gi, "Unity T A");
  s = s.replace(/(?<![A-Za-z])TA\s*技术/g, "T A 技术");
  s = s.replace(/(?<![A-Za-z])TA(?![A-Za-z])/g, "T A");
  s = s.replace(/T A技术/g, "T A 技术");
  s = s.replace(/[ \t]{2,}/g, " ");
  return s.trim();
}

function speakInBrowser(text) {
  return new Promise(resolve => {
    if (!window.speechSynthesis) return resolve(false);
    const utter = new SpeechSynthesisUtterance(speakForTts(text));
    utter.lang = "zh-CN";
    const voices = speechSynthesis.getVoices();
    const zh = voices.find(voice => /Huihui|Xiaoxiao|Xiaoyi|zh-CN|Chinese/.test(`${voice.name} ${voice.lang}`));
    if (zh) utter.voice = zh;
    let done = false;
    const finish = ok => {
      if (done) return;
      done = true;
      resolve(ok);
    };
    utter.onend = () => finish(true);
    utter.onerror = () => finish(false);
    setTimeout(() => finish(false), Math.max(8000, estimatedDuration(text) * 1000 + 2000));
    speechSynthesis.cancel();
    speechSynthesis.speak(utter);
  });
}

async function playFallback(item) {
  start = ctx ? ctx.currentTime : 0;
  gestureStart = start;
  active = item;
  if (item.gesture === "yawn") {
    caption.textContent = "（打哈欠）";
    await sleep(actionDurations.yawn * 1000);
  }
  fallbackMouth = true;
  caption.textContent = (item.kind === "reply" ? "回复： " : "") + item.text;
  if (!await speakInBrowser(item.text)) {
    await sleep(estimatedDuration(item.text) * 1000);
  }
}

async function playSpeech(item) {
  fallbackMouth = false;
  caption.textContent = item.kind === "reply" ? "正在合成回复…" : "正在合成语音…";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  try {
    const res = await fetch("/api/live/speech", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: speakForTts(item.text)}),
      signal: controller.signal,
    });
    if (!res.ok) throw new Error("tts");
    const buffer = await ctx.decodeAudioData(await res.arrayBuffer());
    source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(analyser);
    if (window.__demoDest) source.connect(window.__demoDest);
    start = ctx.currentTime;
    active = item;
    gestureStart = start;
    if (item.gesture === "yawn") {
      caption.textContent = "（打哈欠）";
      await sleep(actionDurations.yawn * 1000);
    }
    caption.textContent = (item.kind === "reply" ? "回复： " : "") + item.text;
    await new Promise((resolve, reject) => {
      source.onended = resolve;
      source.onerror = reject;
      source.start();
    });
  } finally {
    clearTimeout(timer);
    source?.disconnect();
    source = null;
  }
}

async function directorLoop() {
  if (busy || !running) return;
  busy = true;
  try {
    const res = await fetch("/api/live/next");
    if (!res.ok) throw new Error("导演接口不可用");
    const item = await res.json();
    if (!item?.id || !item.text) {
      if (!caption.textContent.includes("正在想")) {
        caption.textContent = "正在想下一句…";
      }
      await sleep(1200);
      return;
    }
    const spoken = Object.assign({}, item, script(item.line || item.text, item.danmaku));
    modeBadge.textContent = item.kind === "reply" ? "回复弹幕" : "讲解中";
    if (item.title) lessonTitle.textContent = item.title;
    try {
      await playSpeech(spoken);
    } catch {
      caption.textContent = "语音暂不可用，改用字幕节奏继续彩排。";
      await playFallback(spoken);
    }
    const remaining = (actionDurations[spoken.gesture] || 0) - (ctx.currentTime - start);
    if (remaining > 0) {
      fallbackMouth = false;
      await sleep(remaining * 1000);
    }
    await fetch("/api/live/ack", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({id: item.id}),
    }).catch(() => {});
    await refreshState();
  } catch (error) {
    caption.textContent = error.message || "播放出错，稍后重试。";
    await sleep(1200);
  } finally {
    active = null;
    fallbackMouth = false;
    busy = false;
    if (running) directorLoop();
  }
}


const demoLines = [
  "（挥手，微笑）我是卡米拉。Unity TA 和 AI 技术都可以问，别愣着。",
  "（跳）跳一下而已，看清楚。",
  "（跳舞）舞也不是不能跳。",
  "（摇头）才不是害羞。",
  "（点头）这还用我点头？",
  "（闭眼）行，闭一下。",
  "（低头）这样可以了吧。",
  "（向左走）往这边挪一点。",
  "（向右走）再回来。",
  "（挑眉）哦？还有问题就直说。",
  "（睡觉）才没有真的睡着……",
];


function startDemoRecorder() {
  window.__demoBlob = null;
  window.__demoDone = new Promise((resolve, reject) => {
    window.__demoDoneResolve = resolve;
    window.__demoDoneReject = reject;
  });
  const stage = document.getElementById("stage");
  const recCanvas = document.createElement("canvas");
  recCanvas.width = 1280;
  recCanvas.height = 720;
  const recCtx = recCanvas.getContext("2d", {alpha: false});
  const bg = stage?.querySelector("img.bg");
  const fgs = stage ? [...stage.querySelectorAll("img.fg")] : [];
  window.__demoRecording = true;
  window.__demoPaint = () => {
    if (!window.__demoRecording) return;
    recCtx.fillStyle = "#120c18";
    recCtx.fillRect(0, 0, 1280, 720);
    try {
      if (bg && bg.complete && bg.naturalWidth) recCtx.drawImage(bg, 0, 0, 1280, 720);
    } catch {}
    try {
      recCtx.drawImage(canvas, 0, 0, 1280, 720);
    } catch {}
    for (const fg of fgs) {
      try {
        if (fg.complete && fg.naturalWidth) recCtx.drawImage(fg, 0, 0, 1280, 720);
      } catch {}
    }
    recCtx.save();
    recCtx.translate(18, 14);
    recCtx.shadowColor = "rgba(0,0,0,0.7)";
    recCtx.shadowBlur = 12;
    recCtx.shadowOffsetY = 2;
    recCtx.fillStyle = "rgba(255,255,255,0.86)";
    recCtx.font = "12px 'Segoe UI',system-ui,sans-serif";
    if (recCtx.letterSpacing !== undefined) recCtx.letterSpacing = "0.2em";
    recCtx.fillText("卡米拉的直播间", 0, 12);
    if (recCtx.letterSpacing !== undefined) recCtx.letterSpacing = "0.04em";
    recCtx.fillStyle = "#ffffff";
    recCtx.font = "700 22px 'Segoe UI',system-ui,sans-serif";
    recCtx.fillText("Unity TA技术", 0, 42);
    recCtx.fillText("AI技术教学", 0, 72);
    recCtx.fillStyle = "#ffe7a8";
    recCtx.font = "700 16px 'Segoe UI',system-ui,sans-serif";
    recCtx.fillText("可以问问题", 0, 96);
    recCtx.restore();
  };
  window.__demoPaint();
  if (!window.__demoDest) {
    window.__demoDest = ctx.createMediaStreamDestination();
    try { analyser.connect(window.__demoDest); } catch {}
  }
  const canvasStream = recCanvas.captureStream(30);
  const tracks = [...canvasStream.getVideoTracks(), ...window.__demoDest.stream.getAudioTracks()];
  const mixed = new MediaStream(tracks);
  const mime = ["video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm;codecs=vp9", "video/webm"]
    .find(type => MediaRecorder.isTypeSupported(type));
  const chunks = [];
  const options = {videoBitsPerSecond: 6_000_000, audioBitsPerSecond: 128_000};
  if (mime) options.mimeType = mime;
  const rec = new MediaRecorder(mixed, options);
  window.__demoRecorder = rec;
  rec.ondataavailable = event => { if (event.data && event.data.size) chunks.push(event.data); };
  rec.onerror = event => {
    console.error("demo recorder error", event.error || event);
    window.__demoDoneReject?.(event.error || event);
  };
  rec.onstop = () => {
    window.__demoRecording = false;
    window.__demoBlob = new Blob(chunks, {type: rec.mimeType || "video/webm"});
    console.log("demo recorder stopped", window.__demoBlob.size, rec.mimeType);
    window.__demoDoneResolve?.(window.__demoBlob);
  };
  rec.start(200);
  console.log("demo recorder started", mime || rec.mimeType, "audioTracks", window.__demoDest.stream.getAudioTracks().length);
}

function stopDemoRecorder() {
  const rec = window.__demoRecorder;
  if (rec && rec.state !== "inactive") rec.stop();
  else window.__demoDoneResolve?.(window.__demoBlob || null);
}

const demoShort = new URLSearchParams(location.search).get("demo") === "short";
const demoShortLines = [
  "（挥手，微笑）我是卡米拉。Unity TA 和 AI 技术都可以问。",
  "（跳）跳一下而已，看清楚。",
  "（跳舞）舞也不是不能跳。",
  "（向左走）往这边挪一点。",
  "（向右走）再回来。",
  "（转圈）转个圈给你看。",
];
const demoRun = demoShort ? demoShortLines : demoLines;

async function runDemo() {
  startGate.hidden = true;
  running = true;
  await ensureAudio();
  startDemoRecorder();
  caption.textContent = "动作表情测试开始。";
  for (const line of demoRun) {
    const spoken = Object.assign({kind: "reply", line, text: line.replace(/^[（(][^）)]*[）)]/, "").trim()}, script(line, line));
    active = spoken;
    gestureStart = ctx.currentTime;
    start = gestureStart;
    try {
      await playSpeech(spoken);
    } catch {
      await playFallback(spoken);
    }
    const remaining = (actionDurations[spoken.gesture] || 1.6) - (ctx.currentTime - gestureStart);
    if (remaining > 0) await sleep(remaining * 1000);
    active = null;
    await sleep(280);
  }
  caption.textContent = "动作测试结束。";
  await sleep(400);
  stopDemoRecorder();
  if (window.__demoDone) await window.__demoDone;
}


const mouthDemoLines = [
  "我是卡米拉。今天讲一点 Unity TA。",
  "把这句听清楚，嘴巴会跟着张开。",
  "好，这一段口型测试结束。",
];

async function runMouthDemo() {
  startGate.hidden = true;
  running = true;
  await ensureAudio();
  if (typeof startDemoRecorder === "function") startDemoRecorder();
  caption.textContent = "口型测试开始。";
  for (const line of mouthDemoLines) {
    const spoken = Object.assign({kind: "reply", line, text: line}, script(line, line));
    active = spoken;
    gestureStart = ctx.currentTime;
    start = gestureStart;
    try {
      await playSpeech(spoken);
    } catch {
      await playFallback(spoken);
    }
    active = null;
    await sleep(220);
  }
  caption.textContent = "口型测试结束。";
  await sleep(400);
  if (typeof stopDemoRecorder === "function") {
    stopDemoRecorder();
    if (window.__demoDone) await window.__demoDone;
  }
}

async function startRehearsal() {
  startGate.hidden = true;
  running = true;
  await ensureAudio();
  caption.textContent = "彩排开始。";
  directorLoop();
}


// Smaller and more forward: roughly half-frame or a bit less, feet toward the front rug.
// Do not zoom in; shrinking (FIT_FEET-FIT_TOP) pulls the camera back.
const FIT_TOP = 0.37, FIT_FEET = 0.87, FIT_X = 0.02;
function fitFullBody(model) {
  model.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(model, true);
  const size = box.getSize(new THREE.Vector3());
  const height = size.y;
  const visible = height / (FIT_FEET - FIT_TOP);
  const dist = visible / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
  const centerZ = (box.min.z + box.max.z) / 2;
  const camY = box.max.y - visible * (0.5 - FIT_TOP);
  camera.position.set(FIT_X, camY, centerZ + dist);
  camera.lookAt(FIT_X, camY, centerZ);
  camera.updateProjectionMatrix();
  window.__lumenFrame = {
    box: {min: box.min.toArray(), max: box.max.toArray()},
    height, visible, dist, camY, centerZ, fov: camera.fov,
  };
  placeGround(box.min.y, (box.min.z + box.max.z) / 2);
  console.log("fitFullBody", JSON.stringify(window.__lumenFrame));
}

window.__lumenMeasure = () => {
  const hidden = ground.visible;
  ground.visible = false;
  renderer.render(scene, camera);
  const w = canvas.width, h = canvas.height;
  const tmp = document.createElement("canvas");
  tmp.width = w; tmp.height = h;
  const c2 = tmp.getContext("2d", {willReadFrequently: true});
  c2.drawImage(canvas, 0, 0);
  const px = c2.getImageData(0, 0, w, h).data;
  let top = h, bottom = -1, left = w, right = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (px[(y * w + x) * 4 + 3] > 40) {
        if (y < top) top = y;
        if (y > bottom) bottom = y;
        if (x < left) left = x;
        if (x > right) right = x;
      }
    }
  }
  ground.visible = hidden;
  renderer.render(scene, camera);
  return {w, h, top, bottom, left, right,
    topFrac: top / h, bottomFrac: bottom / h, ratio: (bottom - top + 1) / h,
    top720: top / h * 720, bottom720: bottom / h * 720, height720: (bottom - top + 1) / h * 720,
    centerXFrac: (left + right) / 2 / w};
};

startGate.addEventListener("click", startRehearsal);

form.addEventListener("submit", async event => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  if (!running) await startRehearsal();
  input.value = "";
  try {
    const res = await fetch("/api/live/danmaku", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text, name: "观众"}),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "弹幕发送失败");
    await refreshState();
  } catch (error) {
    caption.textContent = error.message;
  }
  input.focus();
});

try {
  const {scene: model} = await new GLTFLoader().loadAsync("../assets/character/tripo/lumen-tripo-face-refined.glb?v=mouth-open-1");
  model.traverse(o => {
    if (o.isBone) {
      bones.set(o.name, o);
      o.userData.rest = o.rotation.clone();
      o.userData.restPos = o.position.clone();
    }
    if (o.isMesh) {
      meshes.push(o);
      o.castShadow = true;
      o.receiveShadow = true;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const mat of mats) {
        if (mat && o.morphTargetInfluences) mat.morphTargets = true;
      }
    }
  });
  avatarPivot.add(model);
  if (new URLSearchParams(location.search).has("hast-arm")) {
    const arm = await loadHastArm(bones);
    startGate.hidden = true;
    const controls = document.createElement("p");
    for (const [action, label] of [["raise", "抬右臂"], ["wave", "摆右臂"]]) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = label;
      button.onclick = () => {
        if (hastPreview) return;
        hastPreview = {arm, action, start: performance.now()};
        caption.textContent = "HAST‑SEC 轨迹 · " + label;
      };
      controls.append(button);
    }
    caption.after(controls);
    caption.textContent = "选择 HAST‑SEC 动作";
    requestAnimationFrame(animate);
  } else {
    if (!mouthDemo) fitFullBody(model);
    requestAnimationFrame(animate);
    await refreshState();
    setInterval(refreshState, 800);
    input.focus();
    if (demoMode) await runDemo();
    else if (mouthDemo) await runMouthDemo();
  }
} catch (error) {
  caption.textContent = "角色加载失败：" + error.message;
}
