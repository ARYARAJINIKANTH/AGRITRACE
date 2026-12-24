/* AgriTrace — 3D animated welcome stage + interactive 3D card tilt */

(function () {
  "use strict";

  // ── 1. Interactive 3D perspective tilt for role gateway cards ────────────
  document.querySelectorAll("[data-tilt-card]").forEach(function (card) {
    card.addEventListener("mousemove", function (e) {
      var rect = card.getBoundingClientRect();
      var x = (e.clientX - rect.left) / rect.width - 0.5;
      var y = (e.clientY - rect.top) / rect.height - 0.5;
      var rotateY = (x * 14).toFixed(2);
      var rotateX = (-y * 14).toFixed(2);
      card.style.transform =
        "perspective(900px) rotateX(" + rotateX + "deg) rotateY(" + rotateY + "deg) translateY(-6px)";
    });
    card.addEventListener("mouseleave", function () {
      card.style.transform = "";
    });
  });

  // ── 2. Three.js 3D supply-chain scene on #hero3dCanvas ───────────────────
  var canvas = document.getElementById("hero3dCanvas");
  var stage = document.getElementById("hero3dStage");
  var fallback = document.getElementById("fallback3dOrbit");
  if (!canvas || !stage || !window.THREE) return;

  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas: canvas, alpha: true, antialias: true });
  } catch (err) {
    return; // keep CSS 3D fallback active
  }

  if (fallback) fallback.style.display = "none";

  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(46, 1, 0.1, 100);
  camera.position.set(0, 0.3, 6.2);

  function resize() {
    var w = stage.clientWidth || window.innerWidth;
    var h = stage.clientHeight || 560;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  resize();
  window.addEventListener("resize", resize);

  // Lights
  scene.add(new THREE.AmbientLight(0xdff5e1, 0.85));
  var keyLight = new THREE.PointLight(0x8be28f, 2.2, 24);
  keyLight.position.set(4, 5, 5);
  scene.add(keyLight);
  var goldLight = new THREE.PointLight(0xf3c65f, 1.7, 20);
  goldLight.position.set(-4, -3, 4);
  scene.add(goldLight);

  // Main 3D supply-chain assembly
  var world = new THREE.Group();
  // Shift slightly right on wide screens so left copy stays crisp
  world.position.x = window.innerWidth > 960 ? 1.55 : 0;
  scene.add(world);

  // Inner glowing agricultural core
  var coreGeo = new THREE.IcosahedronGeometry(1.15, 2);
  var coreMat = new THREE.MeshStandardMaterial({
    color: 0x1b7a43,
    emissive: 0x0f4d28,
    roughness: 0.35,
    metalness: 0.25,
    flatShading: true
  });
  var coreMesh = new THREE.Mesh(coreGeo, coreMat);
  world.add(coreMesh);

  // Outer wireframe geodesic shell
  var wireGeo = new THREE.IcosahedronGeometry(1.48, 1);
  var wireMat = new THREE.MeshBasicMaterial({
    color: 0x7ae582,
    wireframe: true,
    transparent: true,
    opacity: 0.36
  });
  var wireMesh = new THREE.Mesh(wireGeo, wireMat);
  world.add(wireMesh);

  // Three tilted 3D orbital trade rings + orbiting node spheres
  var ringSpecs = [
    { radius: 2.05, tiltX: 0.55, tiltZ: 0.25, color: 0x66bb6a, nodeColor: 0x9be29b, speed: 0.65 },
    { radius: 2.45, tiltX: -0.65, tiltZ: 0.5, color: 0xd9a441, nodeColor: 0xffe082, speed: -0.48 },
    { radius: 2.8, tiltX: 0.2, tiltZ: -0.75, color: 0x4fc3f7, nodeColor: 0xb3e5fc, speed: 0.36 }
  ];

  var orbiters = [];
  ringSpecs.forEach(function (spec, idx) {
    var ringGroup = new THREE.Group();
    ringGroup.rotation.x = spec.tiltX;
    ringGroup.rotation.z = spec.tiltZ;

    var torusGeo = new THREE.TorusGeometry(spec.radius, 0.016, 12, 96);
    var torusMat = new THREE.MeshBasicMaterial({
      color: spec.color,
      transparent: true,
      opacity: 0.48
    });
    ringGroup.add(new THREE.Mesh(torusGeo, torusMat));

    // Glowing node orbiting along the ring
    var nodeGeo = new THREE.SphereGeometry(0.11, 20, 20);
    var nodeMat = new THREE.MeshStandardMaterial({
      color: spec.nodeColor,
      emissive: spec.color,
      emissiveIntensity: 0.75,
      roughness: 0.2
    });
    var node = new THREE.Mesh(nodeGeo, nodeMat);
    ringGroup.add(node);

    // Opposite satellite cube for visual depth
    var satGeo = new THREE.OctahedronGeometry(0.085, 0);
    var sat = new THREE.Mesh(satGeo, nodeMat);
    ringGroup.add(sat);

    world.add(ringGroup);
    orbiters.push({
      group: ringGroup,
      node: node,
      sat: sat,
      radius: spec.radius,
      speed: spec.speed,
      phase: idx * 2.1
    });
  });

  // Floating 3D harvest particle field
  var particleCount = 160;
  var positions = new Float32Array(particleCount * 3);
  for (var i = 0; i < particleCount; i++) {
    positions[i * 3] = (Math.random() - 0.5) * 12;
    positions[i * 3 + 1] = (Math.random() - 0.5) * 7.5;
    positions[i * 3 + 2] = (Math.random() - 0.5) * 6 - 1;
  }
  var partGeo = new THREE.BufferGeometry();
  partGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  var partMat = new THREE.PointsMaterial({
    color: 0xc8f7c5,
    size: 0.045,
    transparent: true,
    opacity: 0.75
  });
  var particles = new THREE.Points(partGeo, partMat);
  scene.add(particles);

  // Pointer parallax tracking
  var targetX = 0;
  var targetY = 0;
  window.addEventListener("pointermove", function (e) {
    targetX = (e.clientX / window.innerWidth - 0.5) * 0.7;
    targetY = (e.clientY / window.innerHeight - 0.5) * 0.45;
  });

  var clock = new THREE.Clock();
  function animate() {
    requestAnimationFrame(animate);
    var t = clock.getElapsedTime();

    world.position.x = window.innerWidth > 960 ? 1.55 : 0;
    coreMesh.rotation.y = t * 0.28;
    coreMesh.rotation.x = Math.sin(t * 0.4) * 0.15;
    wireMesh.rotation.y = -t * 0.18;
    wireMesh.rotation.z = t * 0.12;

    orbiters.forEach(function (o) {
      var a = t * o.speed + o.phase;
      o.node.position.set(Math.cos(a) * o.radius, Math.sin(a) * o.radius, 0);
      o.sat.position.set(Math.cos(a + Math.PI) * o.radius, Math.sin(a + Math.PI) * o.radius, 0);
      o.sat.rotation.x = t;
      o.sat.rotation.y = t * 1.2;
    });

    particles.rotation.y = t * 0.04;
    world.rotation.y += (targetX - world.rotation.y) * 0.05;
    world.rotation.x += (targetY - world.rotation.x) * 0.05;

    renderer.render(scene, camera);
  }
  animate();
})();
