import * as T from 'three/webgpu';

export function disposeScene(world: T.Object3D | null, extra: T.Material[] = [], textures = new Set<T.Texture>()) {
  const geometries = new Set<T.BufferGeometry>();
  const materials = new Set(extra);
  world?.traverse((object) => {
    if (object instanceof T.InstancedMesh) object.dispose();
    if (!(object instanceof T.Mesh || object instanceof T.Line)) return;
    geometries.add(object.geometry);
    for (const value of [object.userData.normalMaterial, ...[object.material].flat()])
      if (value instanceof T.Material) materials.add(value);
  });
  for (const material of materials) {
    for (const value of Object.values(material)) if (value instanceof T.Texture) textures.add(value);
    material.dispose();
  }
  for (const geometry of geometries) geometry.dispose();
  const bitmaps = new Set<ImageBitmap>();
  for (const texture of textures) {
    if (texture.image instanceof ImageBitmap) bitmaps.add(texture.image);
    texture.dispose();
  }
  for (const bitmap of bitmaps) bitmap.close();
}
