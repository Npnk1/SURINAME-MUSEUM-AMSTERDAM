// De Vigilantie. De verhoudingen volgen de foto van de doorsnede.
// De ankers zitten in de GLB. De onderstaande uitsneden zijn regieaanwijzingen
// ten opzichte van die punten: breedte, verschuiving, kijkhoek en hoogte.
import * as T from './vendor/three.js';

const photoWidth = 2000 / 75, photoDistance = 27, eye = 5.44;
const lens = photoDistance / photoWidth;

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

// Eén draw call per gedeelde geometrie en materiaal, ook bij vaten met
// meerdere materialen. Bewaar de wereldmatrix van elk afzonderlijk beeldje.
function batchCopies(ship) {
  const batches = new Map();
  ship.traverse(node => {
    if (!node.isMesh) return;
    node.castShadow = node.receiveShadow = true;
    const key = node.geometry.uuid + node.material.uuid;
    if (!batches.has(key)) batches.set(key, []);
    batches.get(key).push(node);
  });
  for (const nodes of batches.values()) {
    if (nodes.length < 2) continue;
    const first = nodes[0];
    const group = new T.InstancedMesh(first.geometry, first.material, nodes.length);
    group.name = first.name;
    nodes.forEach((node, i) => {
      group.setMatrixAt(i, node.matrixWorld);
      node.removeFromParent();
    });
    group.castShadow = group.receiveShadow = true;
    ship.add(group);
  }
}

// Gebruik wereldcoördinaten zodat de nadruk op het dek blijft liggen als
// de bezoeker om het model draait, ook waar de romp meerdere dekken beslaat.
function lighting(scene, renderer, ship, compact) {
  const room = new T.RoomEnvironment();
  const generator = new T.PMREMGenerator(renderer);
  scene.environment = generator.fromScene(room, .04).texture;
  scene.environmentIntensity = .31;
  generator.dispose();
  room.dispose();
  const sun = new T.DirectionalLight(0xfff2e3, 2.98);
  sun.position.set(-7, 18, 9);
  sun.target.position.set(0, 3, 0);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {left:-15, right:15, top:11, bottom:-11, near:1, far:45});
  sun.shadow.camera.updateProjectionMatrix();
  const size = compact ? 1024 : 2048;
  sun.shadow.mapSize.set(size, size);
  sun.shadow.normalBias = .018;
  sun.shadow.bias = -.00012;
  const fill = new T.DirectionalLight(0xfff8f2, .92);
  fill.position.set(4, 2, 12);
  const floor = new T.Mesh(new T.PlaneGeometry(42, 28), new T.ShadowMaterial({opacity:.046}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -.985;
  floor.receiveShadow = true;
  // Vervaag de slagschaduw buiten de houten voet.
  floor.material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <tonemapping_fragment>', `
      gl_FragColor.a *= 1. - smoothstep(.5, 3.1, length(max(abs(vShadowCoordFloor.xz) - vec2(9.4,1.3),vec2(0.))));
      #include <tonemapping_fragment>`);
    shader.vertexShader = 'varying vec3 vShadowCoordFloor;\n' + shader.vertexShader.replace(
      '#include <worldpos_vertex>', '#include <worldpos_vertex>\nvShadowCoordFloor = worldPosition.xyz;');
    shader.fragmentShader = 'varying vec3 vShadowCoordFloor;\n' + shader.fragmentShader;
  };
  scene.add(sun, sun.target, fill, floor, new T.HemisphereLight(0xfff6e5, 0xe7d1bb, .48));
  // Het schip beweegt niet. Bereken de schaduw slechts eenmaal.
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  const light = {
    centre: {value:new T.Vector3()},
    band: {value:new T.Vector2()},
    amount: {value:0},
    radius: {value:0}
  };
  ship.traverse(node => {
    if (!node.isMesh) return;
    node.material.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, light);
      shader.vertexShader = 'varying vec3 modelPoint;\n' + shader.vertexShader.replace(
        '#include <worldpos_vertex>', '#include <worldpos_vertex>\nmodelPoint = worldPosition.xyz;');
      shader.fragmentShader = `
        varying vec3 modelPoint;
        uniform vec2 band;
        uniform vec3 centre;
        uniform float amount, radius;
      ` + shader.fragmentShader.replace('#include <opaque_fragment>', `
        float edge = max(band.x-modelPoint.y, modelPoint.y-band.y);
        float shade = radius > 0.
          ? smoothstep(.5, 1.35, length((modelPoint-centre)*vec3(1.,1.5,.4))/radius)
          : smoothstep(-.05, .18, edge);
        outgoingLight *= mix(1., mix(1.09, .43, shade), amount);
        #include <opaque_fragment>
      `);
    };
  });
  return light;
}

export async function createViewer({canvas, context, ids, progress, place, reducedMotion}) {
  const renderer = new T.WebGLRenderer({canvas, context, antialias:true, alpha:true});
  renderer.toneMapping = T.NeutralToneMapping;
  renderer.toneMappingExposure = 1.05;
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(26, 1, .08, 130);
  const draco = new T.DRACOLoader().setDecoderPath('js/vendor/draco/').setWorkerLimit(2);
  const loader = new T.GLTFLoader().setDRACOLoader(draco);
  const model = await loader.loadAsync('models/vigilantie.glb', e => {
    if (e.total) progress(.12 + .63 * e.loaded / e.total);
  }).finally(() => draco.dispose());
  progress(.8);
  const ship = model.scene;
  scene.add(ship);
  ship.updateMatrixWorld(true);
  const anchors = new Map();
  ship.traverse(node => {
    const id = node.name.toLowerCase();
    if (ids.includes(id)) anchors.set(id, node.getWorldPosition(new T.Vector3()));
  });
  if (anchors.size !== ids.length) throw new Error('Onvolledige ankers in het 3D-model');
  batchCopies(ship);
  const light = lighting(scene, renderer, ship, matchMedia('(max-width: 600px)').matches);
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

  const solids = [];
  ship.traverse(node => {
    if (node.isMesh && /^(Romp_|Dek_|Kajuit|Mast_|Tussendek_Platform|Staanders|Standaard)/.test(node.name)) {
      solids.push(node);
    }
  });
  const ray = new T.Raycaster();
  const tmp = new T.Vector3();
  const hidden = new Set();
  let checked = -Infinity;
  function project(now, force) {
    const check = force || now - checked > 65;
    if (check) checked = now;
    for (const [id, point] of anchors) {
      if (part && id !== part) continue;
      tmp.copy(point).project(camera);
      const x = (1 + tmp.x) / 2, y = (1 - tmp.y) / 2;
      const outside = Math.abs(tmp.z) > 1 || x < .015 || x > .985 || y < .02 || y > .98;
      if (check && !outside) {
        ray.set(camera.position, tmp.subVectors(point, camera.position).normalize());
        ray.far = camera.position.distanceTo(point) - .08;
        if (ray.intersectObjects(solids, false).length) hidden.add(id);
        else hidden.delete(id);
      }
      place(id, x, y, outside || hidden.has(id));
    }
  }

  let width, height, shift = 0, running = false, frame = 0, flight;
  let part, deck, manual = false;
  const point = (x,y,z) => new T.Vector3(x,y,z);
  function framing() {
    const mobile = width < 600;
    let centre, span, yaw, pitch, offset = 0;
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
      // De horizontale camera en de lensverschuiving uit Camera_Foto.
      centre = point(0, eye, 0);
      span = Math.max(photoWidth, 9.9 * camera.aspect);
      offset = eye - (597 - 333.5) / 75;
      yaw = pitch = 0;
    }
    const distance = span * lens;
    return {centre, offset, orbit:new T.Spherical(distance, Math.PI/2 - pitch, yaw)};
  }

  function pose(centre, orbit, offset) {
    controls.target.copy(centre);
    camera.position.setFromSpherical(orbit).add(centre);
    camera.lookAt(centre);
    shift = offset;
  }

  function draw(now, force) {
    // De verschuiving is in modelcoördinaten. Ze verandert samen met de afstand.
    const span = camera.position.distanceTo(controls.target) / lens;
    if (manual && !part && !deck) {
      // De stevens komen bij het draaien naar de lens toe. Geef de romp
      // ruimte zonder de door de bezoeker gekozen vergroting te veranderen.
      const orbit = new T.Spherical().setFromVector3(tmp.subVectors(camera.position, controls.target));
      const side = Math.abs(Math.sin(orbit.theta));
      const top = Math.abs(Math.cos(orbit.phi));
      camera.zoom = 1 / (1 + side * (.5 + top) + Math.max(0, top - .13) * .22);
    }
    camera.setViewOffset(width, height, 0, shift * width / span, width, height);
    renderer.render(scene, camera);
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
      camera.zoom = lerp(flight.zoom,1);
      const orbit = new T.Spherical(lerp(from.radius,to.radius), lerp(from.phi,to.phi), lerp(from.theta,to.theta));
      pose(flight.origin.clone().lerp(end.centre,k), orbit, lerp(flight.shift,end.offset));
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
      pose(end.centre, new T.Spherical(end.orbit.radius * 1.075, Math.PI/2 - .055, -.085), end.offset);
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
    flight = {start:performance.now(), zoom:camera.zoom, duration, end, from, to:end.orbit, previous:light.amount.value,
              origin:controls.target.clone(), shift};
    if (!duration || reducedMotion.matches) {
      camera.zoom = 1;
      pose(end.centre, end.orbit, end.offset);
      light.amount.value = part || deck ? 1 : 0;
      flight = null;
      draw(performance.now(), true);
    } else request();
  }

  function manualStart() {
    // Verplaats het draaipunt van de verschoven fotolens naar het schip.
    if (shift) {
      controls.target.y -= shift;
      shift = 0;
    }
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
    pose(controls.target, orbit, 0);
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
    camera.aspect = w/h;
    camera.fov = 2 * Math.atan(1 / (2 * lens * camera.aspect)) * 180/Math.PI;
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
