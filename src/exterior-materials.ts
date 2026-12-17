import * as T from 'three/webgpu';
import {
  materialColor,
  mix,
  mx_noise_float,
  normalViewGeometry,
  positionLocal,
  positionViewDirection,
  smoothstep,
  texture,
  vec2,
  vec3,
} from 'three/tsl';

const TYRE_RADIUS_MM = 340;
const RIM_RADIUS_MM = 256;
const CAP_DIAMETER_MM = 54;

function rubber(source: T.MeshStandardMaterial, tread: boolean) {
  const tyre = new T.MeshStandardNodeMaterial().copy(source);
  if (tyre.map) tyre.map.anisotropy = 4;
  if (tyre.normalMap) tyre.normalMap.anisotropy = 4;
  const radius = positionLocal.xy.length().mul(TYRE_RADIUS_MM);
  const axial = positionLocal.z.mul(TYRE_RADIUS_MM);
  const arch = smoothstep(0.15, 1, positionLocal.y);
  const opening = smoothstep(49, 114, axial);
  const contact = mix(0.15, 1, smoothstep(-1, -0.8, positionLocal.y));
  const shade = contact.mul(mix(1, mix(0.045, 0.53, opening), arch));
  const grain = positionLocal.mul(165);
  const detail = smoothstep(0.55, 1.25, grain.fwidth().length()).oneMinus();
  const grit = mx_noise_float(grain);
  const wear = mx_noise_float(positionLocal.mul(15)).add(grit.mul(0.5).mul(detail));
  const spray = smoothstep(282, 321, radius).mul(smoothstep(-0.25, 0.35, wear));
  const flecks = smoothstep(0.34, 0.65, grit).mul(detail).mul(spray);
  const rubberTone = vec3(1.35, 1.3, 1.23);
  const pigment = materialColor.rgb.mul(rubberTone).add(vec3(0.041, 0.036, 0.031).mul(flecks));
  if (tread) {
    const ratio = axial.div(90).pow2();
    const profile = radius.add(ratio.mul(1.35)).add(ratio.pow2().mul(3.6));
    const block = mix(smoothstep(332.8, 339.8, profile), 1, smoothstep(89, 105, axial.abs()));
    const path = smoothstep(70, 102, axial.abs()).oneMinus().mul(block);
    const dust = path.mul(wear.mul(0.59).add(0.28).saturate());
    tyre.colorNode = pigment.mul(vec3(1.14, 1.04, 0.93).mul(dust).add(1));
    tyre.aoNode = shade.mul(mix(0.32, 1, block));
    tyre.roughnessNode = mix(0.45, 0.61, path).add(wear.mul(0.06));
  } else {
    const moulding = smoothstep(0.018, 0.038, materialColor.g);
    const bead = smoothstep(245, 265, radius);
    const shoulder = smoothstep(296, 319, radius);
    tyre.colorNode = pigment.mul(wear.mul(0.36).add(1.11)).mul(mix(0.97, 1.2, shoulder));
    tyre.aoNode = shade.mul(mix(0.41, 1, bead));
    tyre.roughnessNode = mix(0.39, 0.56, moulding).add(wear.mul(0.08));
    tyre.normalScale.setScalar(1.08);
  }
  return tyre;
}

function spokePattern(radial: T.Node<'vec2'>) {
  const y = radial.normalize().y;
  return y.mul(y.pow2().mul(y.pow2().mul(16).sub(20)).add(5));
}

function latheMarks(phase: T.Node<'float'>) {
  return phase.sin().mul(smoothstep(1, Math.PI, phase.fwidth()).oneMinus());
}

function machinedFace(source: T.MeshStandardMaterial) {
  const face = new T.MeshPhysicalNodeMaterial({ name: source.name, side: source.side });
  const position = positionLocal.xy.mul(RIM_RADIUS_MM);
  const radius = position.length();
  const boltRadius = 53;
  const boltCount = 5;
  const angularOffset = spokePattern(position)
    .add(1)
    .mul((2 * boltRadius) / boltCount ** 2);
  const distanceSquared = radius.sub(boltRadius).pow2().add(angularOffset.mul(radius));
  const boltShadow = mix(0.35, 1, smoothstep(11 ** 2, 20 ** 2, distanceSquared));
  const hub = mix(0.31, 1, smoothstep(26, 32, radius));
  const lip = mix(1, 0.45, smoothstep(246, 253, radius));
  const arch = mix(1, 0.8, smoothstep(65, 240, position.y));
  face.color.copy(source.color);
  face.aoNode = boltShadow.mul(hub).mul(lip).mul(arch);
  face.metalness = 0.58;
  const finish = mix(0.33, 0.21, smoothstep(39, 172, radius));
  face.roughnessNode = finish.add(latheMarks(radius.mul(1.4)).mul(0.028));
  face.clearcoat = 0.42;
  face.clearcoatRoughness = 0.18;
  return face;
}

function rotor(source: T.MeshStandardMaterial) {
  const steel = new T.MeshStandardNodeMaterial({ name: source.name, side: source.side });
  const radial = positionLocal.xy.sub(vec2(0.0113, 0));
  const fiveSpokes = spokePattern(radial);
  const grooves = latheMarks(radial.length().mul(320)).mul(0.05);
  steel.color.setRGB(0.21, 0.2, 0.19);
  steel.metalness = 0.78;
  steel.roughnessNode = grooves.add(0.34);
  steel.aoNode = mix(0.19, 0.9, smoothstep(-0.84, 0.91, fiveSpokes).oneMinus());
  return steel;
}

function alloy(source: T.MeshStandardMaterial) {
  const rim = new T.MeshPhysicalNodeMaterial({ name: source.name, side: source.side });
  const inside = source.name === 'Rim | deep barrel';
  const position = positionLocal.mul(RIM_RADIUS_MM);
  const cavity = smoothstep(27, 95, position.z);
  const radius = position.xy.length();
  const bevel = smoothstep(228, 252, radius);
  rim.aoNode = mix(0.15, inside ? 0.44 : 0.92, cavity).mul(mix(1, 0.64, bevel));
  rim.color.setRGB(0.049, 0.051, 0.053);
  rim.metalness = 0.69;
  rim.roughness = inside ? 0.47 : 0.315;
  rim.clearcoat = inside ? 0 : 0.24;
  rim.clearcoatRoughness = 0.18;
  return rim;
}

function windowGlass(source: T.MeshStandardMaterial) {
  const glass = new T.MeshPhysicalNodeMaterial({ name: source.name, side: source.side });
  const grazing = normalViewGeometry.dot(positionViewDirection).abs().oneMinus().saturate();
  const opacity = source.name === 'glass_D' ? 0.37 : source.opacity;
  glass.opacityNode = mix(opacity, 0.98, grazing.pow3());
  glass.transparent = true;
  glass.depthWrite = false;
  glass.color.setRGB(0.003, 0.006, 0.006);
  glass.roughness = 0.054;
  glass.metalness = 0;
  glass.clearcoat = 0.46;
  glass.clearcoatRoughness = 0.05;
  glass.specularIntensity = 1;
  return glass;
}

function wheelCap(source: T.MeshStandardMaterial, enamel: T.Texture) {
  const cap = new T.MeshPhysicalNodeMaterial({ name: source.name, side: source.side });
  const scale = RIM_RADIUS_MM / CAP_DIAMETER_MM;
  const uv = positionLocal.xy.mul(vec2(scale, -scale)).add(0.5);
  cap.colorNode = texture(enamel, uv).rgb;
  cap.roughness = 0.235;
  cap.metalness = 0.25;
  cap.clearcoat = 0.62;
  return cap;
}

function finish(source: T.MeshStandardMaterial, enamel: T.Texture | undefined) {
  switch (source.name) {
    case 'CarPaint':
      if (source instanceof T.MeshPhysicalMaterial) source.clearcoatRoughness = 0.078;
      break;
    case 'Tyre sidewall':
    case 'Tyre tread blocks':
      return rubber(source, source.name === 'Tyre tread blocks');
    case 'Rim | diamond cut face':
      return machinedFace(source);
    case 'Wheel | graphite pockets':
    case 'Rim | graphite recess':
    case 'Rim | Orbit Grey undercut':
    case 'Rim | deep barrel':
      return alloy(source);
    case 'Roundel | ivory enamel':
    case 'Roundel | blue enamel':
    case 'Roundel | black enamel':
      if (enamel) return wheelCap(source, enamel);
      break;
    case 'Rotor | swept steel':
      return rotor(source);
    case 'glass_D':
    case 'Glass | rear privacy':
    case 'Panorama':
      return windowGlass(source);
    case 'Optics | clear outer cover':
      source.color.setRGB(0.026, 0.034, 0.035);
      source.opacity = 0.17;
      break;
    case 'Optics | prismatic guide':
      source.emissive.setRGB(0.87, 0.858, 0.72);
      break;
    case 'Grille | chromed vane':
    case 'xLine | polished perimeter':
      source.color.setRGB(0.486, 0.503, 0.517);
      source.roughness = 0.089;
      break;
    case 'xLine | anodised window frame':
      source.roughness = 0.16;
      source.metalness = 0.885;
      break;
    case 'front_seat':
    case 'back_seat':
      source.color.setRGB(2.2, 2.15, 2.1);
      if (source.name === 'back_seat') source.color.multiplyScalar(0.68);
      source.roughness = 0.57;
      if (source instanceof T.MeshPhysicalMaterial) source.specularIntensity = 0.42;
      break;
    case 'Cabin | satin aluminium':
      source.color.multiplyScalar(0.41);
      source.roughness = 0.42;
      break;
    case 'doors':
    case 'Torpeda':
      source.roughness = 0.65;
      if (source instanceof T.MeshPhysicalMaterial) source.specularIntensity = 0.18;
  }
  return source;
}

export function refineExteriorMaterials(root: T.Object3D): void {
  const materials = new Map<T.Material, T.Material>();
  let enamel: T.Texture | undefined;
  let intake: T.Material | undefined;
  root.traverse((mesh) => {
    if (!(mesh instanceof T.Mesh)) return;
    if (mesh.material.name === 'Roundel | printed enamel') enamel = mesh.material.map;
    if (mesh.material.name === 'Intake | shadowed duct') intake = mesh.material;
  });
  function refine(source: T.Material) {
    if (!(source instanceof T.MeshStandardMaterial)) return source;
    const known = materials.get(source);
    if (known) return known;
    const material = finish(source, enamel);
    materials.set(source, material);
    return material;
  }
  root.traverse((mesh) => {
    if (!(mesh instanceof T.Mesh)) return;
    const louvre = mesh.name.startsWith('Lower_intake_louvre') || mesh.name.startsWith('Lower_side_duct_louvre');
    const sill = mesh.parent?.name === 'Lower_grille_sculpted_surround' && mesh.material.name === 'Weather seal';
    const shutter = mesh.parent?.name === 'Active_air_flap' && mesh.material.name === 'black_Shine';
    if (intake && (louvre || sill || shutter)) {
      mesh.material = intake;
      return;
    }
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(refine) : refine(mesh.material);
  });
}
