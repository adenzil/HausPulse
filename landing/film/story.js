const film = document.getElementById("film");
const ctx = film.getContext("2d", { alpha: false });
const WIDTH = 1600;
const HEIGHT = 900;
const FPS = 24;
const WORK = "../../.local/film";
const ink = "#142822";
const paper = "#f6efe5";
const orange = "#fa5523";
const mint = "#8cf3b0";
const white = "#fffaf3";
const units = ["12", "24", "31", "16", "08"];
const languages = ["English", "German", "Turkish", "English", "English"];
const translations = [
  "My shower only runs cold.",
  "No hot water since this morning.",
  "Only cold water in the shower.",
  "No hot water in the kitchen.",
  "The elevator isn't working.",
];
const residentClips = ["woman3", "man", "woman", "man2", "woman2"];
const screens = {};
let mark;
let targets;

function load(url) {
  const image = new Image();
  image.src = url;
  return image.decode().then(() => image);
}

const ready = Promise.all([
  document.fonts.load("750 24px Manrope"),
  document.fonts.load("96px Instrument"),
  load("../public/haus.svg").then((image) => { mark = image; }),
  fetch(`${WORK}/screens/targets.json`).then((response) => response.json())
    .then((data) => { targets = data; }),
]);

function screen(name) {
  if (!screens[name]) screens[name] = load(`${WORK}/screens/${name}.png`);
  return screens[name];
}

function footage(name, time) {
  const frame = String(Math.max(0, Math.floor(time * FPS + 1e-5))).padStart(4, "0");
  return load(`${WORK}/frames/${name}/${frame}.jpg`);
}

function clamp(value) { return Math.min(1, Math.max(0, value)); }
function smooth(value) { const t = clamp(value); return t * t * (3 - 2 * t); }
function mix(a, b, t) { return a + (b - a) * t; }

function rounded(x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

function rect(x, y, w, h, fill, r = 0, stroke) {
  rounded(x, y, w, h, r);
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.4; ctx.stroke(); }
}

function type(string, x, y, size, color = ink, face = "750", align = "left") {
  ctx.fillStyle = color;
  ctx.font = face === "serif" ? `${size}px Instrument` : `${face} ${size}px Manrope`;
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.fillText(string, x, y);
}

function label(string, x, y, color = ink, align = "left") {
  ctx.letterSpacing = "2.7px";
  type(string.toUpperCase(), x, y, 17, color, "800", align);
  ctx.letterSpacing = "0px";
}

function cover(image, x, y, w, h, focus = 0.5) {
  const scale = Math.max(w / image.width, h / image.height);
  const width = w / scale;
  const height = h / scale;
  ctx.drawImage(image, (image.width - width) * focus, (image.height - height) / 2,
    width, height, x, y, w, h);
}

function gradient(x, y, x2, y2, stops) {
  const fill = ctx.createLinearGradient(x, y, x2, y2);
  stops.forEach(([at, color]) => fill.addColorStop(at, color));
  return fill;
}

function clipped(x, y, w, h, r, draw) {
  ctx.save();
  rounded(x, y, w, h, r);
  ctx.clip();
  draw();
  ctx.restore();
}

function card(x, y, w, h, radius, fill) {
  ctx.save();
  ctx.shadowColor = "#07161135";
  ctx.shadowBlur = 37;
  ctx.shadowOffsetY = 14;
  rect(x, y, w, h, fill, radius);
  ctx.restore();
}

function intro(image, time, shower) {
  cover(image, 0, 0, WIDTH, HEIGHT);
  rect(0, 0, WIDTH, HEIGHT, gradient(0, 0, WIDTH, 400, [
    [0, "#0c191bdc"], [0.57, "#0c191b68"], [1, "#0c191b00"],
  ]));
  rect(0, 530, WIDTH, 370, gradient(0, 530, 0, 900, [[0, "#0d191b00"], [1, "#0d191b86"]]));
  ctx.save();
  const arrival = smooth(time / 0.65);
  ctx.globalAlpha = arrival;
  ctx.translate(0, (1 - arrival) * 22);
  rect(76, 329, 38, 4, orange, 2);
  label(shower ? "Same building · Four apartments" : "Lindenhof · A fictional building", 76, 370, white);
  if (shower) {
    type("No hot water.", 73, 476, 126, white, "serif");
  } else {
    type("One cold", 73, 464, 128, white, "serif");
    type("morning.", 73, 572, 128, white, "serif");
    type("Dramatization", 78, 708, 23, "#fffaf3d9", "600");
  }
  ctx.restore();
}

function tap(x, y, phase) {
  if (phase < 0 || phase > 1) return;
  ctx.save();
  ctx.globalAlpha = 1 - phase;
  ctx.strokeStyle = "#ff794e";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(x, y, 9 + phase * 25, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = "#fffaf3";
  ctx.beginPath();
  ctx.arc(x, y, 5, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

async function resident(index, time) {
  const step = Math.min(12, Math.floor(Math.max(time - 0.30, 0) * 7.7));
  const sent = time >= 2.64;
  const phoneState = `phone-${index}-${sent ? "receipt" : time >= 2.15 ? "send" : step}`;
  const [image, phone] = await Promise.all([footage(residentClips[index], time), screen(phoneState)]);
  rect(0, 0, WIDTH, HEIGHT, "#111e1c");
  const photo = [48, 47, 991, 780];
  clipped(...photo, 22, () => {
    cover(image, ...photo, index === 0 ? 0.65 : 0.5);
    rect(48, 475, 991, 352, gradient(48, 475, 48, 827, [[0, "#111a1900"], [1, "#111a19e6"]]));
  });
  label(`Unit ${units[index]}  /  ${languages[index]}`, 91, 665, "#ffd1bd");
  type(`“${translations[index]}”`, 88, 723, 57, white, "serif");
  rect(91, 783, 900, 2, "#ffffff30", 1);
  for (let i = 0; i < 5; i++) {
    rect(91 + i * 36, 783, 27, 2, i <= index ? "#ff754b" : "#ffffff42", 1);
  }
  const x = 1101 + (1 - smooth(time / 0.32)) * 30;
  const y = 55;
  const w = 418;
  const h = w * 650 / 376;
  card(x - 11, y - 11, w + 22, h + 22, 38, "#29362e");
  rect(x - 7, y - 7, w + 14, h + 14, "#101715", 34, "#5c6e60");
  clipped(x, y, w, h, 27, () => ctx.drawImage(phone, x, y, w, h));
  if (!sent && targets[phoneState]) {
    const [tx, ty] = targets[phoneState];
    tap(x + tx * w / 376, y + ty * h / 650, (time - 2.36) / 0.32);
  }
  if (sent) {
    type("✓", x + 24, 814, 22, mint);
    label("Receipt confirmed", x + 51, 815, mint);
  }
}

function pathPoint(t, start, end) {
  return [mix(start[0], end[0], t), mix(start[1], end[1], smooth(t))];
}

function wire(start, end) {
  const half = (start[0] + end[0]) / 2;
  ctx.beginPath();
  ctx.moveTo(...start);
  ctx.bezierCurveTo(half, start[1], half, end[1], ...end);
  ctx.strokeStyle = "#63897963";
  ctx.lineWidth = 2;
  ctx.stroke();
}

function packet(point, color) {
  const [x, y] = point;
  ctx.save();
  ctx.shadowColor = color;
  ctx.shadowBlur = 19;
  rect(x - 11, y - 8, 22, 16, color, 5);
  ctx.restore();
  rect(x - 5, y - 3, 10, 2, "#172a21", 1);
  rect(x - 5, y + 2, 6, 2, "#172a21", 1);
}

function database(time) {
  rect(0, 0, WIDTH, HEIGHT, "#101f1a");
  const glow = ctx.createRadialGradient(800, 493, 25, 800, 493, 680);
  glow.addColorStop(0, "#274b35");
  glow.addColorStop(1, "#101f1a00");
  rect(0, 0, WIDTH, HEIGHT, glow);
  ctx.fillStyle = "#b0e8bc19";
  for (let x = 64; x < WIDTH; x += 32) {
    for (let y = 246; y < 800; y += 32) ctx.fillRect(x, y, 1.6, 1.6);
  }
  label("From phone to maintenance desk", 800, 76, mint, "center");
  type("Every report is saved.", 800, 157, 101, white, "serif", "center");
  label("Resident reports", 90, 275, "#b5cec0");
  label("Review queue", 1254, 275, "#b5cec0");
  let saved = 0;
  let queued = 0;
  units.forEach((unit, index) => {
    const y = 321 + index * 75;
    const point = [652, 365 + index * 53];
    const exit = [948, point[1]];
    const left = [346, y + 29];
    const right = [1254, y + 29];
    const begin = 0.85 + index * 0.65;
    const entered = time - begin;
    const send = entered - 2.05;
    const landed = send >= 1.35;
    const color = index === 4 ? "#f5cb92" : mint;
    if (entered >= 1.35) saved++;
    if (landed) queued++;
    wire(left, point);
    wire(exit, right);
    rect(90, y, 256, 58, "#1c3229", 14, "#5b7c6989");
    rect(105, y + 16, 29, 26, index === 4 ? "#554435" : "#315644", 7);
    type(index === 4 ? "↕" : "·", 119, y + 29, 22, color, "800", "center");
    type(`Unit ${unit}`, 147, y + 29, 22, white);
    type(languages[index], 324, y + 30, 17, "#acc4b7", "600", "right");
    rect(1254, y, 256, 58, landed ? "#254335" : "#162a22", 14, landed ? "#81ba93" : "#3e5e50");
    type(landed ? `Unit ${unit}` : "—", 1273, y + 29, 22, landed ? white : "#668478");
    if (landed) type("In review", 1490, y + 30, 16, "#bce3c8", "700", "right");
    if (entered >= 0 && entered < 1.35) packet(pathPoint(entered / 1.35, left, point), color);
    if (send >= 0 && !landed) packet(pathPoint(send / 1.35, exit, right), color);
  });
  card(654, 315, 292, 342, 34, "#193a2b");
  rect(654, 315, 292, 342, "#193a2b", 34, "#64a980");
  for (let phase = 0; phase < 3; phase++) {
    ctx.strokeStyle = "#7de3a741";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.ellipse(800, 407 + phase * 14, 64, 18, 0, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.fillStyle = mint;
  ctx.beginPath();
  ctx.moveTo(800, 432);
  ctx.bezierCurveTo(754, 401, 790, 367, 800, 347);
  ctx.bezierCurveTo(811, 368, 846, 401, 800, 432);
  ctx.fill();
  rect(798.5, 404, 3, 35, "#1d6848", 1);
  type("MongoDB", 800, 479, 45, white, "serif", "center");
  rect(714, 536, 172, 49, "#274e39", 24);
  type(`${saved} / 5 saved`, 800, 560, 21, mint, "800", "center");
  type(queued === 5 ? "Five originals ready for review" : "One durable record per report",
    800, 750, 24, "#c2d8ca", "650", "center");
}

function semantic(time) {
  rect(0, 0, WIDTH, HEIGHT, "#142824");
  const glow = ctx.createRadialGradient(785, 470, 0, 785, 470, 800);
  glow.addColorStop(0, "#294d3f");
  glow.addColorStop(1, "#14282400");
  rect(0, 0, WIDTH, HEIGHT, glow);
  label("AI matching", 800, 82, mint, "center");
  type("Same issue. Different words.", 800, 169, 102, white, "serif", "center");

  const inputs = [
    { lang: "German · Unit 24", lines: ["Seit heute Morgen habe ich", "kein warmes Wasser."], y: 318 },
    { lang: "Turkish · Unit 31", lines: ["Duştan sadece soğuk", "su geliyor."], y: 496 },
  ];
  for (const [index, item] of inputs.entries()) {
    const center = item.y + 75;
    wire([509, center], [566, 470]);
    ctx.save();
    ctx.globalAlpha = smooth((time - index * 0.35) / 0.5);
    rect(76, item.y, 433, 150, "#efece2", 16);
    label(item.lang, 104, item.y + 34, "#28644c");
    item.lines.forEach((line, i) => type(line, 105, item.y + 73 + i * 33, 25, ink, "700"));
    ctx.restore();
    const transit = (time - 1.25 - index * 0.32) / 1.55;
    if (transit >= 0 && transit < 1) packet(pathPoint(transit, [509, center], [566, 470]), mint);
  }

  card(566, 331, 451, 302, 22, "#1a3b30");
  rect(566, 331, 451, 302, "#1a3b30", 22, "#81b498");
  label("Voyage AI embeddings", 791, 380, mint, "center");
  type("Represent each report’s meaning", 791, 419, 23, white, "650", "center");
  for (let i = 0; i < 13; i++) {
    const strength = smooth((time - 1.75 - i * 0.065) / 0.55);
    const height = 15 + Math.sin(i * 1.65 + 1.1) ** 2 * 22;
    ctx.save();
    ctx.globalAlpha = 0.15 + strength * 0.85;
    rect(687 + i * 16, 462 - height * strength / 2, 8, Math.max(height * strength, 2), mint, 4);
    ctx.restore();
  }
  rect(603, 503, 377, 1, "#7ca99173");
  label("Atlas Vector Search", 791, 545, mint, "center");
  type("Compare open incidents in Lindenhof", 791, 584, 21, white, "650", "center");

  wire([1017, 485], [1078, 485]);
  const hit = smooth((time - 4.65) / 0.48);
  const travel = (time - 3.45) / 1.18;
  if (travel >= 0 && travel < 1) packet(pathPoint(travel, [1017, 485], [1078, 485]), mint);
  rect(1078, 338, 442, 280, "#29483b", 20, "#638b75");
  ctx.save();
  ctx.globalAlpha = hit;
  rect(1078, 338 - 12 * (1 - hit), 442, 280, "#ecefe0", 20);
  label("Suggested incident", 1108, 381, "#28644c");
  type("No hot water", 1107, 443, 60, ink, "serif");
  type("“My shower only runs cold.”", 1108, 512, 27, ink, "700");
  type("English · Original report from unit 12", 1108, 564, 19, "#4e6559", "650");
  ctx.restore();
  if (time < 4.65) type("Searching open incidents…", 1299, 485, 21, "#bed6c8", "650", "center");

  label("Capture uses voyage-4-nano and Atlas Local", 800, 747, "#c8dacf", "center");
}

function browserCard(image, src, dest, kind, loc, phase) {
  const [x, y, width, height] = dest;
  const header = kind ? 40 : 0;
  card(x, y - header, width, height + header, 17, "#e4e9e9");
  clipped(x, y - header, width, height + header, 15, () => {
    if (kind) {
      rect(x, y - header, width, 40, "#e6e9e9");
      ["#a3837a", "#b2a581", "#94a693"].forEach((color, i) => {
        rect(x + 15 + i * 13, y - 24, 7, 7, color, 3.5);
      });
      type("HausPulse  /  Maintenance desk", x + width / 2, y - 19, 13, "#4f6364", "750", "center");
    }
    ctx.drawImage(image, ...src, ...dest);
    if (loc) {
      tap(x + (loc[0] - src[0]) * width / src[2],
        y + (loc[1] - src[1]) * height / src[3], phase);
    }
  });
}

async function desk(name, time, duration, eyebrow, lines, detail, crop) {
  const image = await screen(name);
  rect(0, 0, WIDTH, HEIGHT, paper);
  rect(65, 53, 1470, 1, "#ccc0b4");
  ctx.drawImage(mark, 65, 73, 35, 35);
  type("HausPulse", 109, 91, 24, ink);
  label(eyebrow, 1532, 91, "#576e61", "right");
  rect(70, 386 - lines.length * 38 - 47, 34, 4, orange, 2);
  lines.forEach((line, i) => type(line, 65, 386 - lines.length * 38 + i * 80,
    83, ink, "serif"));
  detail.forEach((line, i) => type(line, 70, 429 + lines.length * 33 + i * 36,
    25, "#506459", "650"));
  const w = crop[2] * crop[4];
  const h = crop[3] * crop[4];
  browserCard(image, crop.slice(0, 4), [1510 - w, 450 - h / 2 + 38, w, h],
    true, targets[name], (time - duration + 0.58) / 0.5);
}

function closing(time) {
  rect(0, 0, WIDTH, HEIGHT, "#132a22");
  const glow = ctx.createRadialGradient(800, 426, 40, 800, 426, 728);
  glow.addColorStop(0, "#365444");
  glow.addColorStop(1, "#132a2200");
  rect(0, 0, WIDTH, HEIGHT, glow);
  ctx.save();
  ctx.globalAlpha = smooth(time / 0.6);
  ctx.drawImage(mark, 755, 177, 90, 90);
  type("HausPulse", 800, 317, 47, white, "800", "center");
  type("Many reports.", 800, 450, 138, white, "serif", "center");
  type("One clear view.", 800, 574, 138, "#ffd2bd", "serif", "center");
  rect(762, 692, 76, 2, "#b67e68", 1);
  ctx.restore();
}

const deskScenes = [
  [33.65, 37.4, "create", "Review", ["Open the first", "incident."],
    ["The first report becomes the", "reference for matching."], [826, 194, 388, 471, 1.31]],
  [45.2, 48.1, "candidate", "Suggested match", ["Compare the", "originals."],
    ["HausPulse surfaces a candidate.", "The coordinator opens the evidence."], [825, 192, 388, 450, 1.44]],
  [48.1, 50.55, "attach-1", "Human confirmation", ["Confirm", "the match."],
    ["This link is the coordinator’s decision."], [825, 193, 388, 572, 1.11]],
  [50.55, 51.45, "attach-2", "Human confirmation", ["Confirm", "the match."],
    ["Review each original before linking."], [825, 193, 388, 572, 1.11]],
  [51.45, 53.4, "separate", "Review", ["Keep the lift", "separate."],
    ["A different fault gets its own incident."], [813, 196, 408, 560, 1.16]],
  [53.4, 56.55, "grouped", "Incidents", ["Five reports.", "Two incidents."],
    ["Four apartments with no hot water.", "One lift fault."], [388, 193, 822, 458, 1.04]],
  [56.55, 60.4, "draft", "Draft ready", ["A German", "work order."],
    ["A template fills in the symptom,", "report count and first report time."], [826, 265, 388, 488, 1.31]],
  [60.4, 65.35, "approved", "Approved locally", ["Approved", "in HausPulse."],
    ["Nothing is sent to the contractor."], [826, 265, 388, 598, 1.08]],
  [65.35, 69.65, "resolved", "After the repair", ["Hot water", "resolved."],
    ["The lift incident stays open."], [34, 185, 800, 304, 1.02]],
];

async function draw(t) {
  ctx.setTransform(film.width / WIDTH, 0, 0, film.height / HEIGHT, 0, 0);
  if (t < 3.4) intro(await footage("building", t), t, false);
  else if (t < 7.4) intro(await footage("shower", t - 3.4), t - 3.4, true);
  else if (t < 21.8) {
    const index = Math.min(3, Math.floor((t - 7.4) / 3.6 + 1e-6));
    await resident(index, t - (7.4 + index * 3.6));
  } else if (t < 22.55) {
    const image = await footage("lift", t - 21.8);
    cover(image, 0, 0, WIDTH, HEIGHT);
    rect(0, 480, WIDTH, 420, gradient(0, 480, 0, 900, [[0, "#0b151200"], [1, "#0b1512d0"]]));
    label("Ground floor", 78, 746, white);
    type("A different problem.", 75, 809, 75, white, "serif");
  } else if (t < 26.15) await resident(4, t - 22.55);
  else if (t < 33.65) database(t - 26.15);
  else if (t >= 37.4 && t < 45.2) semantic(t - 37.4);
  else if (t < 69.65) {
    const [start, end, ...shot] = deskScenes.find((scene) => t >= scene[0] && t < scene[1]);
    await desk(shot[0], t - start, end - start, ...shot.slice(1));
  } else closing(t - 69.65);
  return film.toDataURL("image/jpeg", 0.94);
}
