import * as T from "./assets/three.module.min.js";
import { RoundedBoxGeometry } from "./assets/rounded.js";
const scene = new T.Scene(),
  cam = new T.PerspectiveCamera(54, 1, 0.08, 160);
const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
document.body.prepend(renderer.domElement);
const PI = Math.PI,
  sin = Math.sin,
  cos = Math.cos,
  rand = Math.random;
const red = 0xef1839,
  gold = 0xffb314,
  ink = 0x252043,
  white = 0xfff4df,
  steel = 0x53557c,
  blue = 0x265be4;
const cube = new T.BoxGeometry(),
  sphere = new T.SphereGeometry(0.5, 12, 9),
  drum = new T.CylinderGeometry(0.5, 0.5, 1, 20);
const materials = new Map(),
  rounds = new Map();
function put(p, o, x = 0, y = 0, z = 0) {
  p.add(o);
  o.position.set(x, y, z);
  return o;
}
const group = (p, ...xyz) => put(p, new T.Group(), ...xyz);
function part(p, c, x, y, z, w, h, d, geometry = cube) {
  if (!materials.has(c)) materials.set(c, new T.MeshStandardMaterial({ color: c, roughness: 0.55 }));
  const o = put(p, new T.Mesh(geometry, materials.get(c)), x, y, z);
  o.scale.set(w, h, d);
  return o;
}
const ball = (...args) => part(...args, sphere),
  cyl = (...args) => part(...args, drum);
function round(p, c, x, y, z, w, h, d, r = 0.07) {
  const k = [w, h, d, r].join();
  if (!rounds.has(k)) rounds.set(k, new RoundedBoxGeometry(w, h, d, 1, r));
  return part(p, c, x, y, z, 1, 1, 1, rounds.get(k));
}
// Bake static meshes into one vertex-coloured batch per reusable model.
const paint = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.57 });
function bake(p) {
  const pos = [],
    norm = [],
    colors = [],
    idx = [];
  p.updateMatrixWorld();
  p.traverse((o) => {
    if (!o.isMesh) return;
    const mirror = o.matrixWorld.determinant() < 0,
      g = o.geometry.clone().applyMatrix4(o.matrixWorld),
      offset = pos.length / 3;
    pos.push(...g.attributes.position.array);
    norm.push(...g.attributes.normal.array);
    for (let i = 0; i < g.attributes.position.count; i++)
      o.material.color.toArray(colors, colors.length);
    for (let i = 0; i < (g.index?.count ?? g.attributes.position.count); i++) {
      const j = mirror ? i + 2 - (i % 3) * 2 : i;
      idx.push(offset + (g.index ? g.index.getX(j) : j));
    }
  });
  const g = new T.BufferGeometry();
  for (const [k, v] of Object.entries({ position: pos, normal: norm, color: colors }))
    g.setAttribute(k, new T.Float32BufferAttribute(v, 3));
  g.setIndex(idx);
  return new T.Mesh(g, paint);
}
function texture(w, h, draw) {
  const a = document.createElement("canvas");
  a.width = w;
  a.height = h;
  draw(a.getContext("2d"), w, h);
  const map = new T.CanvasTexture(a);
  map.colorSpace = T.SRGBColorSpace;
  return map;
}
const glow = texture(128, 128, (c) => {
  const g = c.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, "white");
  g.addColorStop(0.24, "#ffffff80");
  g.addColorStop(1, "#ffffff00");
  c.fillStyle = g;
  c.fillRect(0, 0, 128, 128);
});
function light(p, x, y, z, size, color = 0xffbd41) {
  const o = put(
    p,
    new T.Sprite(
      new T.SpriteMaterial({ map: glow, color, blending: T.AdditiveBlending, depthWrite: false }),
    ),
    x,
    y,
    z,
  );
  o.scale.setScalar(size);
}
function shadow(p, w, d, z = 0) {
  const o = put(
    p,
    new T.Mesh(
      new T.PlaneGeometry(w, d),
      new T.MeshBasicMaterial({
        map: glow,
        transparent: true,
        color: 0x230e39,
        depthWrite: false,
        opacity: 0.88,
      }),
    ),
    0,
    0.022,
    z,
  );
  o.rotation.x = -PI / 2;
  return o;
}
const sides = [-1, 1];
function star() {
  const path = new T.Shape();
  for (let i = 0; i < 10; i++) {
    const a = (i * PI) / 5,
      r = i % 2 ? 0.152 : 0.283;
    path[i ? "lineTo" : "moveTo"](sin(a) * r, cos(a) * r);
  }
  path.closePath();
  return new T.ExtrudeGeometry(path, {
    depth: 0.02,
    bevelSize: 0.017,
    bevelThickness: 0.014,
    bevelSegments: 2,
  });
}
const emblem = star();
function coin() {
  const p = new T.Group();
  cyl(p, 0xff9000, 0, 0, 0, 0.78, 0.15, 0.78).rotation.x = PI / 2;
  for (const s of sides) {
    part(p, 0xffde31, 0, 0, 0.073 * s, 1, 1, 1, new T.TorusGeometry(0.35, 0.042, 8, 32));
    part(p, 0xffef4d, 0, 0, 0.09 * s, 1, 1, 1, emblem).rotation.y = s < 0 ? PI : 0;
  }
  const o = bake(p);
  light(o, 0, 0, 0, 1.28, 0xff9222);
  return o;
}
function train(i) {
  const p = new T.Group(),
    c = [blue, 0xff660a, 0x872dec, 0x059470][i],
    body = [white, gold, 0xeacbff, 0xffe6ab][i];
  round(p, body, 0, 1.94, -5, 2.68, 3.32, 10, 0.38);
  round(p, c, 0, 3.45, -5, 2.55, 0.48, 9.95, 0.22);
  round(p, c, 0, 0.73, -5, 2.73, 0.69, 10.08, 0.21);
  round(p, ink, 0, 2.26, -0.02, 2.38, 2.16, 0.23, 0.2);
  round(p, steel, 0, 0.41, 0.07, 2.19, 0.29, 0.32);
  round(p, 0xff9b28, 0, 3.09, 0.11, 0.77, 0.14, 0.05);
  for (const s of sides) {
    round(p, 0x2459a4, s * 0.545, 2.35, 0.1, 1.01, 1.1, 0.09, 0.085);
    part(p, 0x4282da, s * 0.545, 2.66, 0.15, 0.9, 0.12, 0.01);
    cyl(p, gold, s * 0.86, 1.36, 0.15, 0.48, 0.13, 0.48).rotation.x = PI / 2;
    ball(p, white, s * 0.86, 1.36, 0.225, 0.37, 0.37, 0.1);
    part(p, i ? c : red, s * 1.34, 1.4, -5, 0.04, 0.32, 9.4);
    for (let j = 1; j <= 9; j++) {
      const door = j === 2 || j === 8;
      if (door) part(p, steel, s * 1.355, 1.9, -j, 0.05, 1.99, 0.98);
      part(p, ink, s * 1.39, 2.4, -j, 0.06, 1.22, 0.89);
      part(p, 0x2165ab, s * 1.43, 2.4, -j, 0.03, 1.03, 0.74);
      if (i === 2 && !door)
        part(p, [0xff288f, 0x20ecff, gold][j % 3], s * 1.38, 1.26, -j, 0.03, 0.85, 0.52).rotation.x =
          0.69;
      if (door || j === 3 || j === 7)
        cyl(p, ink, s * 1.08, 0.34, -j, 0.69, 0.42, 0.69).rotation.z = PI / 2;
    }
  }
  for (let j = 1; j < 10; j += 2) round(p, steel, 0, 3.73, -j, 1.53, 0.22, 1.2);
  const o = bake(p);
  shadow(o, 4, 18, -5);
  for (const s of sides) light(o, s * 0.86, 1.36, 0.31, 1.4);
  return o;
}
function obstacle(i) {
  const p = new T.Group();
  if (i === 2) {
    part(p, 0x9e411c, 0, 0.54, 0, 1.25, 1.08, 1);
    for (const s of sides) {
      part(p, 0xef9639, 0, 0.54 + s * 0.46, 0.51, 1.27, 0.13, 0.11);
      part(p, 0xef9639, s * 0.55, 0.54, 0.51, 0.14, 1, 0.13);
      part(p, 0xde7329, 0, 0.54, 0.53, 1.32, 0.12, 0.09).rotation.z = s * 0.67;
    }
  } else if (i === 3) {
    for (const x of [-0.74, 0, 0.74]) {
      round(p, ink, x, 0.07, 0, 0.68, 0.14, 0.68);
      for (let j = 0; j < 5; j++)
        part(
          p,
          j % 2 ? white : 0xff4205,
          x,
          0.21 + j * 0.17,
          0,
          1,
          1,
          1,
          new T.CylinderGeometry(0.25 - j * 0.05, 0.3 - j * 0.05, 0.17, 16),
        );
    }
  } else if (i === 5) {
    for (const x of sides) {
      cyl(p, red, x * 0.48, 0.56, 0, 0.88, 1.12, 0.88);
      cyl(p, white, x * 0.48, 0.56, 0, 0.9, 0.37, 0.9);
      for (const y of [0.08, 0.34, 0.79, 1.05]) cyl(p, 0xc01726, x * 0.48, y, 0, 0.94, 0.06, 0.94);
    }
  } else {
    const y = i === 6 ? 1.75 : 0.78;
    for (const s of sides) {
      round(p, steel, s * 0.99, y / 2, 0, 0.22, y, 0.25);
      round(p, steel, s * 0.99, 0.1, 0, 0.42, 0.2, 0.7);
      ball(p, gold, s * 0.99, y + 0.38, 0, 0.24, 0.25, 0.24);
    }
    if (i === 4) round(p, 0x888295, 0, 0.35, 0, 2.5, 0.7, 0.75);
    round(p, i === 1 ? ink : i === 4 ? steel : white, 0, y, 0, 2.58, 0.56, 0.41);
    for (let j = -2; j <= 2; j++)
      part(p, i === 1 || i === 4 ? gold : red, j * 0.49, y, 0.21, 0.26, 0.54, 0.03).rotation.z = -0.42;
  }
  const o = bake(p);
  shadow(o, 3, 1.85);
  return o;
}
const models = [
  ...Array.from({ length: 7 }, (_, i) => obstacle(i)),
  ...Array.from({ length: 4 }, (_, i) => train(i)),
  coin(),
];
// Sunset backdrop stays at infinity while the street moves.
scene.background = texture(2048, 1024, (c, w, h) => {
  const sky = c.createLinearGradient(0, 0, 0, 560);
  ["#6155cc", "#e579bb", "#ff9881", "#ffcf72", "#fff2be"].forEach((v, i) => sky.addColorStop(i / 4, v));
  c.fillStyle = sky;
  c.fillRect(0, 0, w, h);
  const aura = c.createRadialGradient(1024, 244, 40, 1024, 244, 390);
  aura.addColorStop(0, "#ffff9b");
  aura.addColorStop(0.51, "#ffba4e82");
  aura.addColorStop(1, "#ff795000");
  c.fillStyle = aura;
  c.fillRect(0, 0, w, h);
  for (let i = 0; i < 100; i++) {
    c.fillStyle = "#ffe1b634";
    c.beginPath();
    c.ellipse(rand() * w, rand() * 330, rand() * 115, rand() * 6, -0.048, 0, 7);
    c.fill();
  }
  c.fillStyle = "#fffac1";
  c.beginPath();
  c.arc(1024, 244, 50, 0, 7);
  c.fill();
  for (let layer = 0; layer < 2; layer++)
    for (let x = 0; x < w; ) {
      const width = 18 + rand() * 42,
        y = 250 + rand() * 100 + 125 * Math.exp(-Math.abs(x - 1024) / 117) + layer * 52;
      c.fillStyle = layer ? "#986598" : "#d27891";
      c.fillRect(x, y, width, 500);
      c.fillRect(x + width * 0.28, y - 14, width * 0.5, 21);
      c.fillRect(x + width / 2, y - 36, 2, 39);
      c.fillStyle = "#ffbd87";
      for (let a = x + 5; a < x + width - 3; a += 9)
        for (let b = y + 7; b < 490; b += 14) if (rand() < 0.4) c.fillRect(a, b, 4, 7);
      x += width + 3;
    }
});
scene.fog = new T.FogExp2(0xffa387, 0.02);
scene.add(new T.HemisphereLight(0xfff1ff, 0xffadca, 1.56));
put(scene, new T.DirectionalLight(0xffdc98, 2.55), 6, 9, -9);
put(scene, new T.DirectionalLight(0xbfdfff, 1.15), -6, 6, 4);
function resize() {
  cam.aspect = innerWidth / innerHeight;
  cam.fov = Math.max(54, (2 * Math.atan(0.54 / cam.aspect) * 180) / PI);
  cam.updateProjectionMatrix();
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.45, 1550 / innerWidth));
  renderer.setSize(innerWidth, innerHeight);
}
onresize = resize;
resize();
// Fine grain in the track bed breaks up the long surface.
const gravel = texture(256, 256, (c) => {
  c.fillStyle = "#764e59";
  c.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 3400; i++) {
    c.fillStyle = rand() < 0.55 ? "#30113c44" : "#ffc47e38";
    c.fillRect(rand() * 256, rand() * 256, rand() * 5, rand() * 3);
  }
});
gravel.wrapS = gravel.wrapT = T.RepeatWrapping;
gravel.repeat.set(3, 4);
const bed = new T.Mesh(new T.PlaneGeometry(9, 12), new T.MeshLambertMaterial({ map: gravel }));
bed.rotation.x = -PI / 2;
const tag = texture(512, 192, (c) => {
  c.translate(20, 148);
  c.rotate(-0.14);
  c.font = "italic 900 126px sans-serif";
  for (const [width, col] of [
    [27, "#25154d"],
    [13, "#fc357f"],
    [5, "#fff389"],
  ]) {
    c.lineWidth = width;
    c.strokeStyle = col;
    c.strokeText("RUSH!", 0, 0, 450);
  }
  c.fillStyle = "#5efaff";
  c.fillText("RUSH!", 0, 0, 450);
});
const leaf = new T.DodecahedronGeometry(0.5, 0);
function street(n) {
  const p = new T.Group(),
    lamps = [];
  part(p, 0x634356, 0, -0.27, -6, 21, 0.18, 12);
  for (const lane of [-3, 0, 3]) {
    for (let j = 0; j < 16; j++) {
      part(p, j % 3 ? 0x784033 : 0x8a503a, lane, -0.12, -j * 0.75, 2.59, 0.14, 0.28);
      for (const s of sides) {
        part(p, 0x40364e, lane + s * 0.83, -0.049, -j * 0.75, 0.39, 0.06, 0.23);
        part(p, 0xa28d83, lane + s * 1.0, -0.013, -j * 0.75, 0.072, 0.064, 0.085);
      }
      part(p, 0x462d40, lane, -0.165, -j * 0.75 + 0.13, 2.62, 0.04, 0.27);
    }
    for (const s of sides) {
      part(p, steel, lane + s * 0.83, -0.05, -6, 0.16, 0.09, 12);
      part(p, 0xeee1ca, lane + s * 0.83, 0, -6, 0.115, 0.028, 12);
    }
  }
  for (const s of sides) {
    const side = group(p);
    side.scale.x = s;
    part(side, 0xbb8990, 7, 0, -6, 5, 0.45, 12);
    for (let i = 0; i < 12; i++) {
      part(side, 0xffd1a8, 4.62, 0.13, -i - 0.5, 0.32, 0.33, 0.98);
      part(side, ink, 5, 0.68, -i, 0.066, 1, 0.07);
    }
    for (const y of [0.48, 1.11]) part(side, ink, 5, y, -6, 0.09, 0.08, 12);
    for (let k = 0; k < 2; k++) {
      const z = -3 - 6 * k,
        h = 6 + Math.floor(rand() * 4) * 2.3;
      const color = [0xdf534d, 0x369baf, 0xff9754, 0x9966b2, 0xf3af73, 0x5771ab][Math.floor(rand() * 6)];
      part(side, color, 11, h / 2, z, 5, h, 5.97);
      for (const y of [3.52, h]) part(side, 0xffcd9b, 11, y, z, 5.44, 0.27, 6);
      for (let y = 4.76; y < h - 0.5; y += 2.31)
        for (const a of [-1.86, 0, 1.86]) {
          part(side, ink, 8.45, y, z + a, 0.18, 1.72, 1.25);
          part(side, rand() < 0.41 ? 0xffcb63 : 0x42467d, 8.34, y, z + a, 0.07, 1.49, 1.04);
          part(side, color, 8.28, y, z + a, 0.1, 1.53, 0.083);
          part(side, white, 8.26, y - 0.88, z + a, 0.46, 0.13, 1.4);
        }
      for (let j = -2; j <= 2; j++)
        part(side, j % 2 ? 0xffac42 : 0x302650, 8.37, 1.58, z + j, 0.3, 2.48, 0.91);
      for (let j = -2; j <= 2; j++) {
        part(side, 0x452438, 8.17, 1.59, z + j - 0.48, 0.18, 2.6, 0.093);
        part(side, 0xf18243, 8.17, 2.08, z + j, 0.12, 0.077, 0.96);
      }
      for (let j = -5; j <= 5; j++) {
        const c = j % 2 ? white : (n + k) % 2 ? red : 0x00b49a;
        part(side, c, 7.79, 3, z + j * 0.48, 1.64, 0.16, 0.48).rotation.z = 0.3;
        part(side, c, 7, 2.63, z + j * 0.48, 0.09, 0.32, 0.48);
      }
      part(side, 0xbd6054, 5.76, 0.63, z, 0.99, 0.82, 1.42);
      part(side, white, 5.76, 0.99, z, 1.1, 0.16, 1.53);
      for (let j = 0; j < 9; j++)
        part(
          side,
          j % 2 ? 0x74af29 : 0x31834b,
          5.76 + rand() * 0.55,
          1.24,
          z + rand() - 0.5,
          0.71,
          0.71,
          0.79,
          leaf,
        );
      if (!k) {
        cyl(side, 0x772f20, 5.93, 1.94, z, 0.34, 3.6, 0.34);
        for (let j = 0; j < 15; j++)
          part(
            side,
            [0x398342, 0x8fb928, 0x537f24][j % 3],
            5.98 + rand() * 1.75 - 0.87,
            3.57 + rand() * 2,
            z + rand() * 2 - 1,
            2,
            2.42,
            2,
            leaf,
          );
      }
    }
    cyl(side, ink, 5.27, 2, -6, 0.12, 3.81, 0.12);
    cyl(side, steel, 5.27, 0.6, -6, 0.35, 1.1, 0.35);
    cyl(side, ink, 5.27, 3.83, -6, 0.49, 0.17, 0.49);
    part(side, 0xffed7b, 5.27, 4.2, -6, 0.53, 0.7, 0.53, new T.CylinderGeometry(0.54, 0.32, 1, 6));
    part(side, ink, 5.27, 4.77, -6, 0.89, 0.51, 0.89, new T.ConeGeometry(0.5, 1, 8));
    lamps.push([s * 5.27, 4.23, -5.7]);
    if (n % 2) part(side, steel, 4.82, 3.71, -11, 0.17, 7.42, 0.23);
  }
  if (n % 2) {
    part(p, steel, 0, 7.4, -11, 9.8, 0.19, 0.25);
    for (const x of [-3, 0, 3]) part(p, ink, x, 7, -11, 0.14, 0.8, 0.13);
  }
  for (const x of [-3, 0, 3]) part(p, ink, x, 6.6, -6, 0.026, 0.026, 12);
  const o = bake(p);
  put(o, bed.clone(), 0, -0.177, -6);
  for (const xyz of lamps) light(o, ...xyz, 2.5);
  if (n % 3 === 2) {
    const sign = put(
      o,
      new T.Mesh(new T.PlaneGeometry(4, 1.74), new T.MeshBasicMaterial({ map: tag, transparent: true })),
      -8,
      1.6,
      -9,
    );
    sign.rotation.y = PI / 2;
  }
  return o;
}
const blocks = Array.from({ length: 9 }, (_, i) => put(scene, street(i)));
// Articulated runner. Local +Z faces the menu camera.
const hero = group(scene),
  hips = group(hero, 0, 0.83),
  body = group(hips),
  head = group(body, 0, 0.99),
  tail = group(head, 0, 0.12, -0.36);
const hair = 0x532026,
  skin = 0xffa06d,
  denim = 0x315ab6,
  pants = 0x352c54;
ball(head, hair, 0, 0.03, -0.08, 0.89, 0.94, 0.87);
ball(head, skin, 0, -0.042, 0.079, 0.79, 0.79, 0.73);
ball(head, skin, 0, -0.106, 0.439, 0.079, 0.062, 0.05);
ball(head, hair, -0.225, 0.205, 0.316, 0.52, 0.192, 0.21).rotation.z = 0.5;
ball(head, hair, 0.242, 0.19, 0.31, 0.381, 0.17, 0.2).rotation.z = -0.74;
ball(head, red, 0, 0.3, -0.025, 0.978, 0.588, 0.945);
ball(head, white, 0, 0.346, 0.125, 0.8, 0.5, 0.73);
ball(head, red, 0, 0.27, 0.3, 0.99, 0.092, 0.73);
ball(head, red, 0, 0.59, 0, 0.092, 0.06, 0.092);
ball(tail, gold, 0, 0, -0.08, 0.26, 0.23, 0.22);
for (let j = 0; j < 6; j++)
  ball(tail, hair, 0, 0.09 - j * 0.116, -0.23 - 0.082 * j - 0.077 * sin(j), 0.32 - j * 0.024, 0.38, 0.3);
const smile = new T.Mesh(
  new T.TorusGeometry(0.102, 0.017, 8, 20, 1.95),
  new T.MeshBasicMaterial({ color: 0x942031 }),
);
put(head, smile, 0, -0.12, 0.412).rotation.z = -2.54;
round(body, gold, 0, 0.33, 0, 0.6, 0.7, 0.45, 0.19);
ball(body, gold, 0, 0.61, -0.11, 0.85, 0.34, 0.68);
round(body, red, 0, 0.33, -0.34, 0.64, 0.71, 0.31, 0.12);
round(body, 0xc61539, 0, 0.24, -0.5, 0.53, 0.33, 0.1, 0.05);
part(body, gold, 0, 0.35, -0.56, 0.45, 0.02, 0.02);
part(body, gold, 0, 0.21, -0.57, 0.3, 0.3, 0.3, emblem);
ball(hips, pants, 0, 0, 0, 0.61, 0.34, 0.42);
const limbs = sides.map((s) => {
  const x = s * 0.16;
  ball(head, white, x, -0.04, 0.401, 0.162, 0.19, 0.056);
  ball(head, hair, x, -0.044, 0.427, 0.126, 0.165, 0.047);
  ball(head, ink, x, -0.034, 0.442, 0.09, 0.133, 0.035);
  ball(head, white, x - 0.022, -0.006, 0.461, 0.04, 0.046, 0.013);
  ball(head, hair, x, 0.092, 0.4, 0.16, 0.04, 0.06).rotation.z = -s * 0.19;
  ball(head, skin, s * 0.4, -0.08, 0, 0.13, 0.18, 0.13);
  ball(head, hair, s * 0.34, 0.06, 0.22, 0.13, 0.41, 0.17).rotation.z = s * 0.3;
  round(body, denim, x * 1.41, 0.36, 0, 0.21, 0.62, 0.5, 0.09).rotation.z = -s * 0.13;
  round(body, red, x * 1.5, 0.47, 0.19, 0.08, 0.45, 0.13);
  for (const [j, c] of [ink, white, 0x22dfff, blue].entries())
    cyl(body, c, s * (0.23 + j * 0.03), 0.66, 0.23, 0.21 - j * 0.02, 0.07, 0.21 - j * 0.02).rotation.z =
      PI / 2;
  const arm = group(body, s * 0.37, 0.55),
    elbow = group(arm, 0, -0.35);
  round(arm, denim, 0, -0.15, 0, 0.24, 0.5, 0.25, 0.12);
  cyl(arm, white, 0, -0.3, 0.01, 0.25, 0.07, 0.25);
  ball(elbow, skin, 0, -0.12, 0, 0.15, 0.4, 0.16);
  ball(elbow, ink, 0, -0.26, 0, 0.19, 0.21, 0.2);
  const leg = group(hips, x, 0),
    knee = group(leg, 0, -0.36);
  round(leg, pants, 0, -0.16, 0, 0.3, 0.5, 0.34, 0.12);
  round(leg, steel, s * 0.13, -0.25, 0, 0.08, 0.19, 0.27);
  part(leg, gold, s * 0.17, -0.19, 0, 0.02, 0.04, 0.27);
  round(knee, pants, 0, -0.13, 0, 0.28, 0.4, 0.3, 0.1);
  cyl(knee, white, 0, -0.3, 0, 0.18, 0.13, 0.18);
  round(knee, red, 0, -0.37, 0.04, 0.24, 0.2, 0.4, 0.08);
  round(knee, white, 0, -0.43, 0.05, 0.26, 0.09, 0.43, 0.04);
  round(knee, white, 0, -0.37, 0.19, 0.25, 0.13, 0.19);
  part(knee, denim, 0, -0.36, -0.16, 0.2, 0.05, 0.01);
  return { s, leg, knee, arm, elbow };
});
const shade = shadow(scene, 2.35, 2.65);
shade.position.z = 0.26;
// Details visible from the chase camera.
for (const s of sides) {
  round(body, 0xff4653, s * 0.24, 0.36, -0.5, 0.057, 0.09, 0.04);
  for (const y of [0.08, 0.14]) part(body, 0xdd2b3b, s * 0.22, y, -0.548, 0.07, 0.02, 0.02);
}

let state = "menu",
  distance,
  points,
  best = Number(localStorage.escapeBest) || 0,
  coins,
  lane,
  jump,
  slide,
  clock = 0,
  fall,
  step,
  next,
  row;
const active = [],
  pool = models.map(() => []);
function spawn(type, l, d, y = 0) {
  const o = pool[type].pop() || models[type].clone();
  put(scene, o, l * 3, y, distance - d);
  active.push({ type, o, d, alerted: false });
}
function recycle(i) {
  const { type, o } = active.splice(i, 1)[0];
  scene.remove(o);
  pool[type].push(o);
}
function reset(menu = false) {
  for (const b of sparks) {
    b.life = 0;
    b.visible = false;
  }
  while (active.length) recycle(0);
  distance = points = coins = lane = jump = slide = fall = step = row = 0;
  next = 31;
  hero.position.set(0, 0, 0);
  if (menu) {
    spawn(7, -1, 4);
    spawn(8, 1, 6);
    for (const s of sides) for (let j = 0; j < 4; j++) spawn(11, s, 0.1 + j * 1.05, 0.83);
  } else for (let j = 0; j < 9; j++) spawn(11, 0, 4 + j * 2, 0.9);
}
function generate() {
  while (next < distance + 78) {
    const first = row === 0;
    const slots = first ? [0, -1, 1] : [-1, 0, 1];
    if (!first)
      for (let i = 2; i > 0; i--) {
        const j = Math.floor(rand() * (i + 1));
        [slots[i], slots[j]] = [slots[j], slots[i]];
      }
    const count = first || rand() < 0.56 + Math.min(0.44, row * 0.021) ? 2 : 1;
    for (let i = 0; i < count; i++) {
      const r = rand();
      spawn(
        first
          ? i
            ? 7
            : 0
          : r < 0.55
            ? Math.floor(rand() * 6)
            : r < 0.95
              ? 7 + Math.floor(rand() * 4)
              : 6,
        slots[i],
        next,
      );
    }
    for (let i = -3; i <= 4; i++) spawn(11, slots[2], next + 2 * i, 0.88);
    // Even after a 10 m train there are >= 24 m to cross two lanes.
    next += Math.max(34, 39 - row * 0.28) + rand() * 3;
    row++;
  }
}
function action(a) {
  if (state !== "run") return;
  if (a === "JUMP" && !jump) {
    jump = 0.99;
    slide = 0;
    sound("jump");
    return true;
  }
  if (a === "SLIDE" && !jump && !slide) {
    slide = 0.92;
    sound("slide");
    return true;
  }
  const old = lane;
  if (a === "MOVE_LEFT") lane = Math.max(-1, lane - 1);
  if (a === "MOVE_RIGHT") lane = Math.min(1, lane + 1);
  if (old !== lane) sound("shift");
  return old !== lane;
}
const arrows = { ArrowLeft: "MOVE_LEFT", ArrowRight: "MOVE_RIGHT", ArrowUp: "JUMP", ArrowDown: "SLIDE" };
onkeydown = (e) => {
  if (e.repeat) return;
  if (arrows[e.key]) {
    e.preventDefault();
    const lane_before = lane;
    const accepted = !!action(arrows[e.key]);
    cameraEvent("keyboard", { command: arrows[e.key], lane_before, accepted });
  }
  if (["Escape", "p", "P"].includes(e.key)) pause();
  if (e.code === "KeyB" && !e.ctrlKey && !e.metaKey && !e.altKey) cameraEvent("marker");
};
const sparks = Array.from({ length: 32 }, () => part(scene, 0xffdf35, 0, -2, 0, 0.08, 0.16, 0.08, leaf));
let spark = 0;
function update(dt) {
  const speed = 9 + Math.min(6, distance / 195);
  distance += dt * speed;
  step += dt * (12 + speed * 0.31);
  hero.position.x +=
    Math.sign(lane * 3 - hero.position.x) * Math.min(Math.abs(lane * 3 - hero.position.x), dt * 13);
  jump = Math.max(0, jump - dt);
  slide = Math.max(0, slide - dt);
  hero.position.y = 9 * jump * (0.99 - jump);
  generate();
  for (let i = active.length - 1; i >= 0; i--) {
    const a = active[i],
      { o, d, type } = a,
      z = (o.position.z = distance - d);
    if (z > 18) {
      recycle(i);
      continue;
    }
    const x = Math.abs(hero.position.x - o.position.x);
    if (type === 11) {
      if (x < 0.92 && Math.abs(z) < 0.68 && hero.position.y < 1.35) {
        for (let k = 0; k < 8; k++) {
          const b = sparks[spark++ % 32];
          b.position.copy(o.position);
          b.life = 0.39;
          b.angle = (k * PI) / 4;
        }
        coins++;
        sound("coin");
        recycle(i);
      }
      continue;
    }
    const train = type >= 7;
    if (train && !a.alerted && z > -18) {
      sound("train");
      a.alerted = true;
    }
    if (
      x < (train ? 1.51 : 1.31) &&
      z > -0.39 &&
      z < (train ? 10.25 : 0.44) &&
      (train || (type === 6 ? !slide : hero.position.y < 1.04))
    ) {
      finish();
      break;
    }
  }
  points = Math.floor(distance * 10) + coins * 50;
}
function animate(dt) {
  const menu = state === "menu",
    run = state === "run" || state === "pause",
    lean = (lane * 3 - hero.position.x) * 0.1;
  const wave = run ? sin(step) : 0.07 * sin(clock * 3);

  if (state === "over") fall = Math.min(1, fall + dt * 2.6);
  hero.rotation.y = menu ? 0.24 * sin(clock) : PI - lean;
  hips.rotation.set(slide ? -1.02 : fall * 1.34, 0, lean * 0.48);
  hips.position.y = slide ? 0.36 : 0.83 + 0.052 * wave * wave + 0.018 * sin(clock * 4) - fall * 0.53;
  body.rotation.set(run ? 0.18 : 0, wave * 0.17, -lean * 0.45);
  head.rotation.x = run ? -0.13 : 0.05 * sin(clock * 2);
  tail.rotation.set(0.24 + wave * 0.22, 0, 0.39 * sin(clock * 5));
  for (const { s, leg, knee, arm, elbow } of limbs) {
    leg.rotation.x = slide ? -1.25 : jump ? -0.56 + s * 0.64 : -s * wave * 0.85 - (run ? 0.27 : 0);
    leg.rotation.z = s * 0.11;
    knee.rotation.x = slide ? 0.2 : jump ? 1 : run ? 0.53 + 0.54 * cos(step) * s : 0.06;
    arm.rotation.x = s * wave * 0.92 + (run ? 0.42 : 0);
    arm.rotation.z = s * (jump ? 1.17 : 0.21 + Math.abs(wave) * 0.21);
    elbow.rotation.x = run ? -1.24 : -0.24;
  }
  shade.position.x = hero.position.x;
  for (const b of sparks)
    if (b.life > 0) {
      b.life -= dt;
      b.position.x += cos(b.angle) * dt * 2;
      b.position.y += (sin(b.angle) * 2 + 2) * dt;
      b.position.z += dt * 4;
      b.visible = b.life > 0;
    }
  blocks.forEach(
    (o, i) =>
      (o.position.z = 12 + (distance % 108) - i * 12 - ((distance % 108) - i * 12 >= 12 ? 108 : 0)),
  );
  for (const { o, type, d } of active) if (type === 11) o.rotation.y = clock * 2.4 + d * 0.12;
  cam.position.set(hero.position.x * 0.72, menu ? 2.05 : 4.48, menu ? 5.35 : 7.32);
  cam.rotation.x = menu ? -0.144 : -0.247;
  renderer.render(scene, cam);
}
const $ = (id) => document.getElementById(id);
const tracks = {};
for (const name of [
  "rush",
  "start",
  "tick",
  "train",
  "jump",
  "slide",
  "shift",
  "coin",
  "over",
  "crash",
  "record",
]) {
  tracks[name] = new Audio("assets/" + name + ".wav");
}
const music = tracks.rush;
music.loop = true;
let muted = false,
  stream,
  timer;
function volume() {
  for (const a of Object.values(tracks)) a.volume = muted ? 0 : $("volume").value / 100;
  $("waves").style.opacity = muted || !music.volume ? 0 : 1;
  $("mute").ariaLabel = muted ? "Unmute" : "Mute";
}
volume();
$("volume").oninput = () => {
  muted = false;
  volume();
};
$("mute").onclick = () => {
  muted = !muted;
  volume();
};
function sound(name) {
  const a = tracks[name];
  a.currentTime = 0;
  a.play().catch(() => {});
}
function show(mode, title = "", info = "", button = "") {
  state = document.body.dataset.state = mode;
  $("title").textContent = title;
  $("info").innerHTML = info;
  $("again").textContent = button;
  $("again").hidden = !button;
}
// Correlate input frames with game decisions without waiting for any response.
let cameraSession = null;
let lastFrame = 0;
function cameraEvent(event, details = {}) {
  if (!cameraSession) return;
  const body = JSON.stringify({
    session: cameraSession, event, frame_id: lastFrame, ...details,
    game_state: state, lane, x: +hero.position.x.toFixed(3), y: +hero.position.y.toFixed(3),
    jump_s: +jump.toFixed(3), slide_s: +slide.toFixed(3),
    distance_m: +distance.toFixed(2), browser_ms: Math.round(performance.now()),
  });
  fetch("/camera/event", {
    method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true,
  }).catch(() => {}); // Diagnostics must not interrupt the game.
}
function disconnect(reason = "exit") {
  cameraEvent(reason);
  cameraSession = null;
  lastFrame = 0;
  clearTimeout(timer);
  stream?.close();
  stream = null;
  $("activeMode").textContent = "";
  traceMove = null;
  $("preview").hidden = $("confidence").hidden = true;
  $("preview").removeAttribute("src");
}
function menu() {
  disconnect();
  music.pause();
  reset(true);
  show("menu");
}
function start() {
  disconnect();
  reset();
  sound("start");
  sound("rush");
  show("calibrate", "GET READY", "Opening camera…", "Use arrows");
  $("gesture").textContent = "Connecting…";
  connect();
}
function keyboard(message) {
  disconnect();
  $("gesture").textContent = "CV unavailable · Arrow keys";
  if (state === "calibrate") {
    show("calibrate", "ARROW KEYS", message + "<br>← → Move &nbsp; ↑ Jump &nbsp; ↓ Slide", "PLAY NOW");
    timer = setTimeout(() => show("run"), 2000);
  }
}
function pause() {
  if (state === "run") {
    music.pause();
    cameraEvent("pause");
    show("pause", "PAUSED", "Press P or Escape to resume", "RESUME");
  } else if (state === "pause") {
    show("run");
    cameraEvent("resume");
    music.play().catch(() => {});
  }
}
function finish() {
  disconnect("game_over");
  music.pause();
  sound("crash");
  points = Math.floor(distance * 10) + coins * 50;
  const record = points > best;
  best = Math.max(points, best);
  localStorage.escapeBest = best;
  show(
    "over",
    "GAME OVER",
    (record ? "NEW HIGH SCORE<br>" : "") +
      "Score " +
      points +
      " &nbsp; • &nbsp; " +
      Math.floor(distance) +
      " m<br>Coins " +
      coins +
      " &nbsp; • &nbsp; Best " +
      best,
    "RESTART",
  );
  timer = setTimeout(() => {
    sound("over");
    if (record) timer = setTimeout(() => sound("record"), 820);
  }, 390);
}
$("start").onclick = start;
$("menu").onclick = menu;
$("pause").onclick = pause;
$("again").onclick = () => {
  if (state === "pause") pause();
  else if (state === "calibrate") {
    disconnect();
    $("gesture").textContent = "Keyboard · Arrow keys";
    show("run");
  } else start();
};
onpagehide = menu;
document.onvisibilitychange = () => {
  if (document.hidden && state === "run") pause();
};
// Opt in for a single local session with /?cvdebug=1. Never log images.
const cvDebug = new URLSearchParams(location.search).get("cvdebug") === "1";
let traceMove;
const headTips = $("tips").innerHTML;
$("mode").onchange = () => {
  $("tips").innerHTML = $("mode").value === "hand"
    ? "Index <b>→</b> Right · Index + middle <b>←</b> Left<br>Open palm <b>↑</b> Jump · Fist <b>↓</b> Slide"
    : headTips;
};
$("mode").onchange();
function connect() {
  const params = new URLSearchParams({mode: $("mode").value});
  if (cvDebug) params.set("cvdebug", "1");
  if (params.get("mode") === "direct" && new URLSearchParams(location.search).get("classic") === "1") {
    params.set("classic", "1");
  }
  $("activeMode").textContent = $("mode").selectedOptions[0].textContent;
  const es = (stream = new EventSource("/camera?" + params));
  let lastCommand = "—", last = "",
    seq = 0;
  es.onerror = () => {
    if (cvDebug) console.warn("[CV] stream closed", es.readyState);
    if (stream === es) keyboard("Camera connection unavailable.");
  };
  es.onmessage = (e) => {
    if (stream !== es) return;
    const data = JSON.parse(e.data);
    if (data.session) {
      cameraSession = data.session;
      return;
    }
    if (data.frame_id) lastFrame = data.frame_id;
    if (data.error) {
      keyboard(data.error);
      return;
    }
    if (data.frame) {
      $("preview").hidden = false;
      $("preview").src = "data:image/jpeg;base64," + data.frame;
    }
    if (data.status) {
      if (last !== data.status && data.status.startsWith("Get ready")) sound("tick");
      last = data.status;
      $("gesture").textContent = "Calibration";
      $("info").textContent = "Face forward, head upright. " + last;
      return;
    }
    // Hand mode starts as soon as tracking is available.
    if (state === "calibrate") {
      if (data.ready) {
        show("run");
        cameraEvent("running");
      }
      else $("info").textContent = params.get("mode") === "hand"
        ? "Show either hand to start."
        : "Face forward and hold NEUTRAL to start.";
    }
    if (cvDebug && !data.frame) console.log("[CV received]", JSON.stringify(data), state);
    if (data.command && data.seq > seq) {
      seq = data.seq;
      const lane_before = lane;
      const accepted = !!action(data.command);
      if (accepted) lastCommand = data.command;
      cameraEvent("action", { command: data.command, seq, lane_before, accepted });
      if (cvDebug) {
        console.log("[CV action]", seq, data.command, state, "lane", lane, "jump", jump, "slide", slide);
        if (state === "run") traceMove = seq;
      }
    } else if (cvDebug && data.command) {
      console.warn("[CV] duplicate or invalid sequence", data.seq);
    }
    if (params.get("mode") === "hand") {
      $("confidence").hidden = true;
      $("gesture").textContent = data.gesture + "\nLast action: " + lastCommand;
      return;
    }
    const forest = data.confidence !== undefined;
    $("confidence").hidden = !forest;
    if (forest) $("confidence").value = data.confidence;
    const reading = forest
      ? Math.round(data.confidence * 100) + "%"
      : data.roll === undefined ? "" : "Roll " + data.roll + "° · Pitch " + data.pitch + "°";
    $("gesture").textContent = [data.gesture, reading,
      data.ready ? "Ready" : forest ? "Return to NEUTRAL" : "Show your face"].filter(Boolean).join("\n");
  };
}
menu();
let previous = performance.now(),
  slow = 0;
function loop(now) {
  const dt = Math.max(0, Math.min(0.1, (now - previous) / 1000));
  previous = now;
  if (dt > 0.04 && state === "run" && ++slow > 24) {
    slow = 0;
    const ratio = renderer.getPixelRatio();
    if (ratio > 0.71) renderer.setPixelRatio(Math.max(0.7, ratio * 0.82));
  } else if (dt < 0.03) slow = 0;
  if (state !== "pause") {
    clock += dt;
    if (state === "run") {
      for (let t = dt; t > 0 && state === "run"; t -= 0.016) update(Math.min(0.016, t));
      $("score").innerHTML =
        "<strong>" +
        String(points).padStart(6, "0") +
        "</strong><b>★ " +
        coins +
        "</b> " +
        Math.floor(distance) +
        " m<small>BEST " +
        Math.max(best, points) +
        "</small>";
    }
    animate(dt);
    if (traceMove && dt > 0) {
      console.log("[CV pose]", traceMove, "x", hero.position.x, "y", hero.position.y, "hips", hips.position.y);
      traceMove = null;
    }
  }
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
