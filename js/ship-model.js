// De Vigilantie. De verhoudingen volgen de foto van de doorsnede.
// De ankers zitten in de GLB. De onderstaande uitsneden zijn regieaanwijzingen
// ten opzichte van die punten: breedte, verschuiving, kijkhoek en hoogte.
import * as T from './vendor/three.js';

// De foto is een panorama van dichtbij, uit twee standpunten: rechts van de
// grote mast en links ervan. Naar de achtersteven zakt het linker oogpunt.
// Dezelfde getallen staan in models/foto_maten.py.
const photo = {distance:10, eye:[-1.52, 5.31], left:[-6.83, 5.26, 4.68], seam:-2.42};
// Het beeldvak rond het hele schip, met vlag en standaard.
const home = {x:-.55, y:3.42, width:28.1, height:10.1};
const lens = 27 * 75 / 2000;

const shots = {
  vlag:      [   8,  2.20,  -.73,   .13,   .08],
  kajuit:    [ 6.6,   .62,   .14,  -.13,   .06],
  bovendek:  [ 7.6, -1.69,   .19,  -.22,   .17],
  reis:      [  16,  1.24, -1.53,   .14,   .14],
  aandek:    [7.32,  -.66,  -.12,  .024,   .17],
  verzet:    [ 4.5,  -.60,   .20,   .09,  .085],
  tussendek: [ 4.9,  1.82,   .22,   .08,  .075],
  scheiding: [ 4.9,     0,   .02,  -.14,   .06],
  ruim:      [ 6.2,  -.70,  -.16,  -.16,   .08],
  schip:     [ 9.3,  -.88, -1.13,   .15,   .09]
};

const decks = {
  // hoogte van de kijkas, breedte, azimut, elevatie, dekgrenzen
  bovendek:  [4.44,    21,  -.13,   .23,  2.94,     8],
  tussendek: [2.32,    15,   .06,   .04,  1.72,  2.96],
  ruim:      [1.03,    17,  -.12,   .06,   .18,  1.72]
};

// Schuift een punt zo dat het vanuit het rechter oogpunt op dezelfde plek
// staat als op de foto vanuit het linker. amount is 1 in het fotostandpunt.
function shear(point, amount) {
  if (point.x > photo.seam) return point;
  const [x, y, low] = photo.left;
  const a = T.MathUtils.clamp((point.x + 8.6) / 3, 0, 1);
  const k = amount * -point.z / photo.distance;
  point.x += k * (x - photo.eye[0]);
  point.y += k * (low + (y - low) * a - photo.eye[1]);
  return point;
}

// Het licht is in Blender berekend en zit in het bestand: in één lichtkaart
// voor het hout en in de hoekpuntkleur voor de mensen en de leeuw. Hier komt
// alleen de glans erbij, want die beweegt mee met de kijker.
const vertexHead = `
  uniform float photoAmount, eyeSide, colourScale;
  varying vec3 modelPoint;
  varying float seamSide;
  centroid varying vec2 woodUv, lightUv;
`;
// Smalle kantjes lezen anders net naast hun eigen plek in de textuur.
const vertexUv = `
  #include <uv_vertex>
  #ifdef USE_MAP
    woodUv = vMapUv;
  #endif
  #ifdef USE_LIGHTMAP
    lightUv = vLightMapUv;
  #endif
`;
const vertexColour = `
  #include <color_vertex>
  vColor *= vColor * colourScale;
`;
const vertexPoint = `
  #include <begin_vertex>
  modelPoint = transformed;
  float behind = -transformed.z / ${photo.distance.toFixed(1)};
  if (eyeSide < .5) {
    float a = clamp((transformed.x + 8.6) / 3., 0., 1.);
    transformed.xy += photoAmount * behind * vec2(${(photo.left[0] - photo.eye[0]).toFixed(3)},
      mix(${photo.left[2].toFixed(2)}, ${photo.left[1].toFixed(2)}, a) - ${photo.eye[1].toFixed(2)});
  }
  // De naad tussen beide opnamen ligt achter de grote mast.
  seamSide = transformed.x - (${photo.seam.toFixed(2)} - .9 * photoAmount * behind);
`;
const fragmentHead = `
  varying vec3 modelPoint;
  varying float seamSide;
  centroid varying vec2 woodUv, lightUv;
  uniform vec2 band;
  uniform vec3 centre, gloss;
  uniform float amount, radius, lightScale, eyeSide, split, photoAmount, outer, vein;
  vec3 lampShine(vec3 lamp, vec3 view, vec3 normal, PhysicalMaterial material) {
    vec3 l = normalize((viewMatrix * vec4(lamp - modelPoint, 0.)).xyz);
    return BRDF_GGX(l, view, normal, material) * saturate(dot(normal, l));
  }
  void main() {
    if (split > .5 && (eyeSide < .5 ? seamSide > 0. : seamSide < 0.)) discard;
`;
// Reliëf in echte maten: dan breekt de houtnerf de glans op elk scherm even sterk.
const fragmentRelief = `
  #ifdef USE_BUMPMAP
    uniform sampler2D bumpMap;
    uniform float bumpScale;
    float relief(vec2 at) { return dot(texture2D(bumpMap, at).rgb, vec3(.2126, .7152, .0722)); }
    vec2 dHdxy_fwd() {
      return bumpScale * (vec2(relief(vBumpMapUv + dFdx(vBumpMapUv)), relief(vBumpMapUv + dFdy(vBumpMapUv))) - relief(vBumpMapUv));
    }
    vec3 perturbNormalArb(vec3 position, vec3 normal, vec2 slope, float faceDirection) {
      vec3 dx = dFdx(position), dy = dFdy(position);
      vec3 r1 = cross(dy, normal), r2 = cross(normal, dx);
      float det = dot(dx, r1) * faceDirection;
      return normalize(abs(det) * normal - sign(det) * (slope.x * r1 + slope.y * r2));
    }
  #endif
`;
const fragmentMap = `
  #ifdef USE_MAP
    diffuseColor *= texture2D(map, woodUv);
  #endif
`;
const fragmentLight = `
  vec3 coat = gloss;
  #ifdef USE_LIGHTMAP
    vec3 baked = texture2D(lightMap, lightUv, -.75).rgb;
    baked *= baked * baked * lightScale;
    float lit = dot(baked, vec3(.3, .6, .1));
    reflectedLight.indirectDiffuse = diffuseColor.rgb * baked * 1.03;
    coat *= vColor.a;
  #else
    float lit = vColor.a;
    reflectedLight.indirectDiffuse = diffuseColor.rgb * 1.1;
  #endif
  #ifdef USE_BUMPMAP
    // Donkere nerven en groeven in het hout onderbreken de glans van de lak.
    vec3 here = texture2D(map, woodUv).rgb, around = texture2D(map, woodUv, 5.).rgb;
    float bare = dot(here, vec3(.3, .6, .1)) / max(dot(around, vec3(.3, .6, .1)), .01);
    coat *= mix(1., min(bare * bare, 2.), vein);
  #endif
  material.specularColor = coat;
  // Kijk vanuit het standpunt dat bij deze kant van de foto hoort.
  vec3 eye = cameraPosition;
  if (eyeSide < .5) eye.xy += photoAmount * eye.z / ${photo.distance.toFixed(1)} * vec2(${(photo.left[0] - photo.eye[0]).toFixed(3)}, ${(photo.left[1] - photo.eye[1]).toFixed(3)});
  vec3 seen = normalize((viewMatrix * vec4(eye - modelPoint, 0.)).xyz);
  // De museumlampen hangen rechts van het midden voor het achterschip en links voor het voorschip.
  float front = smoothstep(-2.4, 3.4, modelPoint.x);
  vec3 near = mix(vec3(2.9, 18.3, 16.), vec3(3.7, 13.3, 10.6), smoothstep(-5.6, -4.4, modelPoint.x));
  vec3 shine = vec3(0.);
  if (front < 1.) shine += (1. - front) * lampShine(near, seen, normal, material);
  if (front > 0.) shine += front * lampShine(vec3(-17.9, 29.5, 20.), seen, normal, material);
  // Van achteren kijk je tegen de lampen in: daar zou alles wit uitslaan. Hoog in de masten is het licht zachter.
  vec3 toEye = normalize(eye - modelPoint);
  shine *= mix(.1, 1., smoothstep(-.5, .35, toEye.z)) * mix(1., .4, smoothstep(5.3, 6.4, modelPoint.y)) * mix(1., .15, smoothstep(5.8, 6.7, modelPoint.y));
  // De lak van de boegspriet vangt een tweede lamp, rechts boven de boeg.
  if (modelPoint.x > 6.4 && modelPoint.y > 4.4) shine += .25 * smoothstep(-.5, .35, toEye.z) * lampShine(vec3(18.7, 25.6, 21.), seen, normal, material);
  reflectedLight.directSpecular = min(shine * lit * PI, vec3(1.6));
  // Weerspiegeling: naar voren de donkere zaal, naar binnen het verlichte hout.
  vec3 mirror = inverseTransformDirection(reflect(-seen, normal), viewMatrix);
  bool between = modelPoint.y < 2.93;
  float level = modelPoint.y < 1.7 ? .2 : between ? 1.7 : modelPoint.y > 4.5 && (modelPoint.x < -3.3 || modelPoint.x > 4.3) ? 4.5 : 2.93;
  float down = 1. - smoothstep(-.2, .12, mirror.y);
  float deckAt = modelPoint.z + mirror.z * max(modelPoint.y - level, 0.) / max(-mirror.y, .05);
  float hullAt = modelPoint.y + (3.2 + modelPoint.z) * mirror.y / max(-mirror.z, .1);
  float inside = (1. - outer) * max(down * (1. - smoothstep(-.3, .3, deckAt)),
    (1. - down) * smoothstep(-.1, .4, -mirror.z) * (between ? 1. : 1. - smoothstep(4.4, 5.2, hullAt)));
  reflectedLight.indirectSpecular = mix(vec3(.048, .055, .066) * min(1., lit * 1.5 + .06), vec3(.36, .165, .042) * min(1., lit * 1.5 + .03), inside)
    * EnvironmentBRDF(normal, seen, coat, 1., material.roughness);
`;
const fragmentFocus = `
  float edge = max(band.x-modelPoint.y, modelPoint.y-band.y);
  float shade = radius > 0.
    ? smoothstep(.5, 1.35, length((modelPoint-centre)*vec3(1.,1.5,.4))/radius)
    : smoothstep(-.05, .18, edge);
  outgoingLight *= mix(1., mix(1.09, .43, shade), amount);
  #include <opaque_fragment>
`;
// Beeldkromme van de telefoon, met het beetje strooilicht dat het donker op
// de foto zijn warme kleur geeft.
const fragmentCurve = `
  gl_FragColor.rgb = 1. - exp(-gl_FragColor.rgb - vec3(.0045, .0019, .0004));
`;

function lighting(ship, {lichtschaal, kleurschaal}, anisotropy) {
  const light = {
    centre: {value:new T.Vector3()},
    band: {value:new T.Vector2()},
    amount: {value:0},
    radius: {value:0},
    photoAmount: {value:1}
  };
  const cache = new Map();
  function dress(source, side, split, outer) {
    const key = source.uuid + side + split + outer;
    if (cache.has(key)) return cache.get(key);
    const material = source.clone();
    const {glans = .1, glanskleur = [1,1,1], relief = 0, nerf = 0} = source.userData;
    if (material.aoMap) {
      material.lightMap = material.aoMap;
      material.aoMap = null;
    }
    if (material.map) material.map.anisotropy = anisotropy;
    if (relief) {
      material.bumpMap = material.map;
      material.bumpScale = .02 * relief;
    }
    const own = {
      eyeSide: {value:side},
      split: {value:split},
      outer: {value:outer},
      gloss: {value:new T.Vector3(...glanskleur).multiplyScalar(.08 * glans)},
      vein: {value:nerf},
      lightScale: {value:lichtschaal},
      colourScale: {value:kleurschaal}
    };
    material.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, light, own);
      shader.vertexShader = vertexHead + shader.vertexShader
        .replace('#include <uv_vertex>', vertexUv)
        .replace('#include <color_vertex>', vertexColour)
        .replace('#include <begin_vertex>', vertexPoint);
      shader.fragmentShader = shader.fragmentShader
        .replace('void main() {', fragmentHead)
        .replace('#include <bumpmap_pars_fragment>', fragmentRelief)
        .replace('#include <map_fragment>', fragmentMap)
        .replace('#include <lights_fragment_end>', fragmentLight)
        .replace('#include <opaque_fragment>', fragmentFocus)
        .replace('#include <tonemapping_fragment>', fragmentCurve);
    };
    cache.set(key, material);
    return material;
  }
  // Wat bij de naad staat, is vanuit beide standpunten te zien en wordt twee
  // keer getekend, elk tot aan de naad. Elke figuur hoort bij één standpunt.
  const meshes = [];
  ship.traverse(node => { if (node.isMesh && node.name !== 'Verdekking') meshes.push(node); });
  for (const mesh of meshes) {
    let owner = mesh;
    while (owner && !owner.userData.oog) owner = owner.parent;
    let left, right;
    if (owner) {
      left = owner.userData.oog === 'links';
      right = !left;
    } else if (/^(Mast_Grootmast|Kettingen)/.test(mesh.name) || /^(Mast_Grootmast|Kettingen)/.test(mesh.parent.name)) {
      right = true;
    } else {
      const {min, max} = mesh.geometry.boundingBox || (mesh.geometry.computeBoundingBox(), mesh.geometry.boundingBox);
      const deep = Math.max(0, -min.z);
      left = min.x < photo.seam + .441 * deep;
      right = max.x > photo.seam - .09 * deep;
    }
    const split = left && right ? 1 : 0;
    const outer = /^(Romp_Buitenhuid|Standaard|Vlag)/.test(mesh.name) || /^(Romp_Buitenhuid|Standaard|Vlag)/.test(mesh.parent.name) ? 1 : 0;
    if (split) {
      const twin = new T.Mesh(mesh.geometry, dress(mesh.material, 0, 1, outer));
      twin.name = mesh.name;
      mesh.parent.add(twin);
    }
    mesh.material = dress(mesh.material, right ? 1 : 0, split, outer);
    // De verschuiving in de shader kent de browser niet: altijd tekenen.
    mesh.frustumCulled = false;
  }
  return light;
}

// Zachte schaduw onder de houten voet.
function contactShadow() {
  const floor = new T.Mesh(new T.PlaneGeometry(42, 28), new T.ShadowMaterial({opacity:.16}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -.99;
  floor.material.onBeforeCompile = shader => {
    shader.vertexShader = 'varying vec2 floorPoint;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', '#include <begin_vertex>\nfloorPoint = position.xy;');
    shader.fragmentShader = 'varying vec2 floorPoint;\n' + shader.fragmentShader.replace(
      'opacity * ( 1.0 - getShadowMask() )',
      'opacity * pow(1. - smoothstep(0., 1.9, length(max(abs(floorPoint) - vec2(9.2, 1.1), vec2(0.)))), 2.)');
  };
  return floor;
}

export async function createViewer({canvas, context, ids, progress, place, reducedMotion}) {
  const renderer = new T.WebGLRenderer({canvas, context, antialias:true, alpha:true});
  renderer.toneMapping = 0;
  const scene = new T.Scene();
  // camera volgt de bediening, view is de lens die daaruit volgt.
  const camera = new T.PerspectiveCamera(26, 1, .08, 160);
  const view = new T.PerspectiveCamera(26, 1, .08, 160);
  const draco = new T.DRACOLoader().setDecoderPath('js/vendor/draco/').setWorkerLimit(4);
  const loader = new T.GLTFLoader().setDRACOLoader(draco);
  const model = await loader.loadAsync('models/vigilantie.glb', e => {
    if (e.total) progress(.12 + .63 * e.loaded / e.total);
  }).finally(() => draco.dispose());
  progress(.8);
  const ship = model.scene;
  scene.add(ship);
  ship.updateMatrixWorld(true);
  const anchors = new Map();
  let screen;
  ship.traverse(node => {
    const id = node.name.toLowerCase();
    if (ids.includes(id)) anchors.set(id, node.getWorldPosition(new T.Vector3()));
    if (node.name === 'Verdekking') screen = node;
  });
  if (anchors.size !== ids.length || !screen) throw new Error('Onvolledige ankers in het 3D-model');
  // Een grof schip dat je niet ziet: genoeg om te weten wat waarachter zit.
  screen.visible = false;
  screen.material.side = 2;
  const light = lighting(ship, model.asset.extras, Math.min(8, renderer.capabilities.getMaxAnisotropy()));
  scene.add(contactShadow());

  const controls = new T.OrbitControls(camera, canvas);
  controls.enablePan = false;
  controls.enableDamping = true;
  controls.dampingFactor = .12;
  controls.rotateSpeed = .36;
  controls.minPolarAngle = .18;
  controls.maxPolarAngle = Math.PI * .59;
  controls.minDistance = 2.5;
  controls.maxDistance = 42;
  // De pagina houdt de verticale veegbeweging. Een horizontale veeg en
  // knijpen beginnen op het canvas. Een gewoon muiswiel scrolt de pagina.
  canvas.style.touchAction = 'pan-y';
  canvas.addEventListener('wheel', e => {
    if (!e.ctrlKey && !e.metaKey) e.stopImmediatePropagation();
  }, {capture:true, passive:true});

  const ray = new T.Raycaster();
  const tmp = new T.Vector3(), origin = new T.Vector3();
  const hidden = new Set();
  let checked = -Infinity;
  function project(now, force) {
    const check = force || now - checked > 65;
    if (check) checked = now;
    const amount = light.photoAmount.value;
    for (const [id, point] of anchors) {
      if (part && id !== part) continue;
      shear(tmp.copy(point), amount).project(view);
      const x = (1 + tmp.x) / 2, y = (1 - tmp.y) / 2;
      const outside = Math.abs(tmp.z) > 1 || x < .015 || x > .985 || y < .02 || y > .98;
      if (check && !outside) {
        // Kijk vanuit het standpunt dat bij deze kant van de foto hoort.
        origin.copy(view.position);
        if (point.x < photo.seam) {
          const k = amount * origin.z / photo.distance;
          origin.x += k * (photo.left[0] - photo.eye[0]);
          origin.y += k * (photo.left[1] - photo.eye[1]);
        }
        ray.set(origin, tmp.subVectors(point, origin).normalize());
        ray.far = origin.distanceTo(point) - .12;
        if (ray.intersectObject(screen, false).length) hidden.add(id);
        else hidden.delete(id);
      }
      place(id, x, y, outside || hidden.has(id));
    }
  }

  let width, height, still = 1, running = false, frame = 0, flight;
  let part, deck, manual = false;
  const point = (x,y,z) => new T.Vector3(x,y,z);
  function framing() {
    const mobile = width < 600;
    let centre, span, yaw, pitch;
    if (part) {
      const [size, dx, dy, az, el] = shots[part];
      centre = anchors.get(part).clone().add(point(dx, dy, 0));
      span = size * (mobile && part !== 'aandek' ? .87 : 1);
      yaw = az;
      pitch = el;
    } else if (deck) {
      const [y, size, az, el] = decks[deck];
      centre = point(.3, y, -.7);
      span = size * (mobile ? .65 : 1);
      yaw = az;
      pitch = el;
    } else {
      centre = point(home.x, home.y, 0);
      span = Math.max(home.width, home.height * camera.aspect);
      yaw = pitch = 0;
    }
    return {centre, still:part || deck ? 0 : 1, orbit:new T.Spherical(span * lens, Math.PI/2 - pitch, yaw)};
  }

  function pose(centre, orbit) {
    controls.target.copy(centre);
    camera.position.setFromSpherical(orbit).add(centre);
    camera.lookAt(centre);
  }

  // Recht van voren staat de lens waar de fotograaf stond: dichtbij en iets
  // naast het midden, met het beeldvak op de doorsnede. Bij het draaien gaat
  // hij vloeiend over in een gewone lens op ruimere afstand.
  function aim() {
    const orbit = new T.Spherical().setFromVector3(tmp.subVectors(camera.position, controls.target));
    const turned = Math.hypot(orbit.theta, orbit.phi - Math.PI/2);
    const amount = still * (1 - T.MathUtils.smoothstep(turned, .015, .5));
    let span = orbit.radius / lens;
    if (manual && !part && !deck) {
      // De stevens komen bij het draaien naar de lens toe. Geef de romp
      // ruimte zonder de door de bezoeker gekozen vergroting te veranderen.
      const side = Math.abs(Math.sin(orbit.theta));
      const top = Math.abs(Math.cos(orbit.phi));
      span *= 1 + side * (.5 + top) + Math.max(0, top - .13) * .22;
    }
    const distance = 1 / T.MathUtils.lerp(1 / (span * lens), 1 / photo.distance, amount);
    const dx = amount * (photo.eye[0] - controls.target.x), dy = amount * (photo.eye[1] - controls.target.y);
    camera.updateMatrixWorld();
    view.quaternion.copy(camera.quaternion);
    view.position.set(dx, dy, distance).applyQuaternion(view.quaternion).add(controls.target);
    view.near = Math.min(.08 * distance, 1);
    view.far = distance + 40;
    view.fov = 2 * Math.atan(span / view.aspect / 2 / distance) * 180/Math.PI;
    view.setViewOffset(width, height, -dx * width / span, dy * width / span, width, height);
    view.updateMatrixWorld();
    light.photoAmount.value = amount;
  }

  function draw(now, force) {
    aim();
    renderer.render(scene, view);
    project(now, force);
  }

  function request() {
    if (running && !frame) frame = requestAnimationFrame(tick);
  }
  function tick(now) {
    frame = 0;
    if (!running) return;
    if (flight) {
      const {start, end, duration, from, to, previous} = flight;
      const t = reducedMotion.matches ? 1 : Math.min(1, Math.max(0, (now-start)/duration));
      const k = t*t*t*(10 + t*(6*t - 15));
      const lerp = (a,b) => T.MathUtils.lerp(a,b,k);
      const orbit = new T.Spherical(lerp(from.radius,to.radius), lerp(from.phi,to.phi), lerp(from.theta,to.theta));
      still = lerp(flight.still, end.still);
      pose(flight.origin.clone().lerp(end.centre,k), orbit);
      light.amount.value = lerp(previous, part || deck ? 1 : 0);
      if (t === 1) flight = null;
      else request();
      draw(now, !flight);
    } else {
      const moving = controls.update();
      draw(now, !moving);
      if (moving) request();
    }
  }
  function select(id, level, duration = 0, intro = false) {
    part = id;
    deck = level;
    manual = false;
    canvas.classList.remove('is-exploring');
    // Laat een oude sleepbeweging niet doorlopen na de cameravlucht.
    controls.enableDamping = false;
    const before = camera.position.clone();
    controls.update();
    camera.position.copy(before);
    controls.enableDamping = !reducedMotion.matches;
    const end = framing();
    if (intro && !reducedMotion.matches) {
      still = 1;
      pose(end.centre, new T.Spherical(end.orbit.radius * 1.075, Math.PI/2 - .055, -.085));
    }
    if (part) {
      // Houd ook de mensen en objecten naast een uit het midden geplaatst anker in het licht.
      light.centre.value.copy(anchors.get(id)).lerp(end.centre, .65);
      light.radius.value = shots[id][0] * .38;
    } else if (deck) {
      light.radius.value = 0;
      light.band.value.set(...decks[level].slice(4));
    }
    const from = new T.Spherical().setFromVector3(tmp.subVectors(camera.position, controls.target));
    flight = {start:performance.now(), still, duration, end, from, to:end.orbit, previous:light.amount.value,
              origin:controls.target.clone()};
    if (!duration || reducedMotion.matches) {
      still = end.still;
      pose(end.centre, end.orbit);
      light.amount.value = part || deck ? 1 : 0;
      flight = null;
      draw(performance.now(), true);
    } else request();
  }

  function manualStart() {
    if (flight) light.amount.value = part || deck ? 1 : 0;
    flight = null;
    manual = true;
    canvas.classList.add('is-exploring');
    request();
  }
  function step(zoom, turn = 0, tilt = 0) {
    manualStart();
    const orbit = new T.Spherical().setFromVector3(tmp.subVectors(camera.position, controls.target));
    orbit.radius *= zoom;
    orbit.theta += turn;
    orbit.phi += tilt;
    pose(controls.target, orbit);
    controls.update();
  }
  // Wacht bij één vinger op de richting van het gebaar. Een gewone
  // tik of verticale paginaveeg mag de fotocamera niet verplaatsen.
  let pendingTouch;
  canvas.addEventListener('pointerdown', e => {
    if (e.pointerType === 'touch') pendingTouch = e.isPrimary ? e : null;
  }, true);
  canvas.addEventListener('pointermove', e => {
    if (!pendingTouch || pendingTouch.pointerId !== e.pointerId) return;
    const dx = Math.abs(e.clientX - pendingTouch.clientX);
    if (dx < 5 || dx < Math.abs(e.clientY - pendingTouch.clientY)) {
      e.stopImmediatePropagation();
      return;
    }
    pendingTouch = null;
    manualStart();
  }, true);
  for (const event of ['pointerup', 'pointercancel']) {
    canvas.addEventListener(event, () => { pendingTouch = null; }, true);
  }
  controls.addEventListener('start', () => { if (!pendingTouch) manualStart(); });
  controls.addEventListener('change', request);
  const keys = {ArrowLeft:[1,-.12],ArrowRight:[1,.12],ArrowUp:[1,0,-.09],ArrowDown:[1,0,.09],
                '+':[.8],'=':[.8],'-':[1.25]};
  canvas.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey || !Object.hasOwn(keys,e.key)) return;
    e.preventDefault();
    step(...keys[e.key]);
  });
  function resize(w,h) {
    if (!w || !h) return;
    width = w;
    height = h;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height, false);
    camera.aspect = view.aspect = w/h;
    camera.updateProjectionMatrix();
    if (!manual && (!flight || reducedMotion.matches)) select(part,deck);
    else request();
  }
  return {
    select, resize, zoom:step,
    show(on) {
      running = on;
      controls.enabled = on;
      if (!on) flight = null;
    }
  };
}
