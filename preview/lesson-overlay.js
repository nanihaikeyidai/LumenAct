const title = document.querySelector("#board-title");
const points = document.querySelector("#board-points");
const caption = document.querySelector("#spoken-caption");

function phrases(text) {
  return text.match(/[^，。！？；、,.!?;]+[，。！？；、,.!?;]*/gu)?.map(part => part.trim()).filter(Boolean) ?? [];
}

function subtitleChunks(text) {
  const chunks = [];
  let current = "";
  for (const phrase of phrases(text)) {
    if (current && (current + phrase).length > 23) {
      chunks.push(current);
      current = "";
    }
    const tokens = phrase.match(/[A-Za-z0-9_.-]+(?: [A-Za-z0-9_.-]+)?|./gu) ?? [];
    for (const token of tokens) {
      if (current && (current + token).length > 27) {
        chunks.push(current);
        current = "";
      }
      current += token;
    }
  }
  if (current.trim()) chunks.push(current.trim());
  return chunks;
}

function lessonContent(item) {
  if (item.kind !== "lesson") return null;
  const explicitTitle = item.title && item.title !== "即兴讲解";
  const topic = item.title && item.title !== "即兴讲解" ? item.title :
    item.text.match(/法线贴图|Shader Graph|GPU Instancing|后处理|光照贴图|渲染管线|合批|阴影|材质|PBR/i)?.[0] || "讲解要点";
  if (/法线贴图.*Normal Map/i.test(item.text)) {
    return {topic: explicitTitle ? topic : "法线贴图", bullets: ["选中法线贴图", "Texture Type 设为 Normal Map", "按法线数据导入"]};
  }
  const bullets = phrases(item.text).map(part => part.replace(/[，。！？；、,.!?;]+$/u, ""))
    .filter(part => part.length >= 6 && !/^(大家好|我是卡米拉)/.test(part)).slice(0, 3);
  return bullets.length ? {topic, bullets:bullets.map(part => part.length > 42 ? part.slice(0, 41) + "…" : part)} : null;
}

let timeline = null;
export function beginCaptions(item, now, duration) {
  const segments = subtitleChunks(item.text);
  let total = 0;
  const ends = segments.map(segment => {
    total += Array.from(segment.replace(/[A-Za-z0-9]+/g, word => "字".repeat(Math.ceil(word.length / 2)))).length;
    return total;
  });
  timeline = {segments, ends, total, now, duration};
  const content = lessonContent(item);
  if (content) {
    title.textContent = content.topic;
    points.replaceChildren(...content.bullets.map(text => {
      const point = document.createElement("li");
      point.textContent = text;
      point.hidden = true;
      return point;
    }));
  }
  if (item.kind === "lesson") timeline.points = [...points.children];
  updateCaptions(now);
}

export function updateCaptions(now) {
  if (!timeline) return;
  const {segments, ends, total, now:start, duration} = timeline;
  const progress = Math.min(.99999, Math.max(0, (now - start) / duration));
  const line = segments[ends.findIndex(end => progress * total < end)] || "";
  if (caption.textContent !== line) caption.textContent = line;
  caption.hidden = !line;
  const items = timeline.points;
  if (items?.length) {
    const active = Math.min(items.length - 1, Math.floor(progress * items.length));
    items.forEach((point, index) => {
      point.hidden = index > active;
      if (index === active) point.setAttribute("aria-current", "true");
      else point.removeAttribute("aria-current");
    });
  }
}

export function endCaptions() {
  for (const point of timeline?.points ?? []) {
    point.hidden = false;
    point.removeAttribute("aria-current");
  }
  timeline = null;
  caption.hidden = true;
}
