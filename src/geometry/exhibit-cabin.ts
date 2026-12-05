import * as T from 'three/webgpu';

const seatMaterials = new Set(['front_seat', 'back_seat']);
const screen = { x: 769, y: 921, width: 218, height: 82 };
const atlasSize = 1024;

function matchAtlas(source: T.Texture, canvas: HTMLCanvasElement) {
  const texture = source.clone();
  texture.source = new T.TextureSource(canvas);
  texture.needsUpdate = true;
  return texture;
}

function grainMap() {
  const size = 128;
  const pixels = new Uint8Array(size * size * 4);
  let seed = 17241;
  for (let index = 0; index < pixels.length; index += 4) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    const value = 112 + (seed >>> 26);
    pixels.set([value, value, value, 255], index);
  }
  const texture = new T.DataTexture(pixels, size, size, T.RGBAFormat);
  texture.wrapS = texture.wrapT = T.RepeatWrapping;
  texture.minFilter = T.LinearMipMapLinearFilter;
  texture.magFilter = T.LinearFilter;
  texture.generateMipmaps = true;
  texture.repeat.set(9, 9);
  texture.needsUpdate = true;
  return texture;
}

function drawDisplay(context: CanvasRenderingContext2D) {
  context.save();
  context.translate(screen.x + screen.width, screen.y);
  context.scale(-1, 1);
  const backdrop = context.createLinearGradient(0, 0, 0, screen.height);
  backdrop.addColorStop(0, '#111518');
  backdrop.addColorStop(1, '#21262a');
  context.fillStyle = backdrop;
  context.fillRect(0, 0, screen.width, screen.height);
  context.font = '500 6.7px sans-serif';
  context.fillStyle = '#b9c3c9';
  context.fillText('BMW X1', 7, 10);
  context.fillText('14:43', 194, 10);

  const tiles = [
    { title: 'Автомобиль', caption: 'Режим Comfort' },
    { title: 'Медиа', caption: 'Радио FM' },
    { title: 'Навигация', caption: 'Выбрать маршрут' },
  ];
  for (const [index, tile] of tiles.entries()) {
    const left = 6 + index * 69;
    context.fillStyle = index === 0 ? '#3f2729' : '#30383d';
    context.fillRect(left, 16, 66, 53);
    context.fillStyle = index === 0 ? '#a84a4a' : '#646b70';
    context.fillRect(left, 16, 66, 2);
    context.fillStyle = '#d6dce0';
    context.font = '600 7.3px sans-serif';
    context.fillText(tile.title, left + 5, 28);
    context.font = '500 5.4px sans-serif';
    context.fillText(tile.caption, left + 5, 63);
    context.strokeStyle = '#b8c2c7';
    context.lineWidth = 1;
    if (index === 0) {
      context.beginPath();
      context.moveTo(left + 17, 50);
      context.lineTo(left + 21, 44);
      context.lineTo(left + 29, 43);
      context.lineTo(left + 34, 37);
      context.lineTo(left + 45, 37);
      context.lineTo(left + 51, 44);
      context.lineTo(left + 53, 50);
      context.closePath();
      context.stroke();
      for (const center of [left + 25, left + 46]) {
        context.beginPath();
        context.arc(center, 50, 2.4, 0, Math.PI * 2);
        context.stroke();
      }
    } else if (index === 1) {
      for (const [bar, height] of [8, 13, 21, 10, 16].entries()) {
        context.fillRect(left + 21 + bar * 5, 53 - height, 2, height);
      }
    } else {
      context.beginPath();
      context.moveTo(left + 23, 51);
      context.lineTo(left + 48, 38);
      context.lineTo(left + 41, 54);
      context.lineTo(left + 35, 47);
      context.closePath();
      context.stroke();
    }
  }
  context.restore();
}

function adjustCabinAtlas(material: T.MeshStandardMaterial) {
  const original = material.map;
  const source = original?.image;
  if (
    !original ||
    !(source instanceof HTMLImageElement || (typeof ImageBitmap !== 'undefined' && source instanceof ImageBitmap))
  )
    return;
  const dashboard = material.name === 'Torpeda';
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = atlasSize;
  const context = canvas.getContext('2d', { willReadFrequently: true })!;
  context.drawImage(source, 0, 0, atlasSize, atlasSize);
  const image = context.getImageData(0, 0, atlasSize, atlasSize);
  const { data } = image;
  for (let y = 0; y < atlasSize; y++) {
    for (let x = 0; x < atlasSize; x++) {
      const offset = (y * atlasSize + x) * 4;
      const red = data[offset];
      const green = data[offset + 1];
      const blue = data[offset + 2];
      const luminance = red * 0.2126 + green * 0.7152 + blue * 0.0722;
      if (dashboard && x >= 257 && x <= 651 && y <= 171) {
        const dial = luminance < 148 ? luminance * 0.26 : 38.5 + (luminance - 148) * 1.93;
        data.set([dial, dial * 1.015, dial * 1.045], offset);
      } else if (blue - red > 18 && blue - green > 8) {
        data.set([Math.min(81, luminance * 1.21), luminance * 0.52, luminance * 0.53], offset);
      } else if (dashboard && y > 603 && y < 740 && x > 42 && x < 828 && luminance > 96) {
        data.set([red * 0.74, green * 0.745, blue * 0.76], offset);
      }
    }
  }
  context.putImageData(image, 0, 0);
  if (dashboard) {
    drawDisplay(context);
    const emission = document.createElement('canvas');
    emission.width = emission.height = atlasSize;
    const emissionContext = emission.getContext('2d')!;
    emissionContext.fillStyle = '#000';
    emissionContext.fillRect(0, 0, atlasSize, atlasSize);
    drawDisplay(emissionContext);
    material.emissiveMap = matchAtlas(original, emission);
    material.emissive.setHex(0xffffff);
    material.emissiveIntensity = 0.62;
  }
  material.map = matchAtlas(original, canvas);
  original.dispose();
}

export function tuneExhibitCabin(interior: T.Object3D, door: T.Object3D) {
  const materials = new Set<T.MeshStandardMaterial>();
  for (const group of [interior, door]) {
    group.traverse((object) => {
      if (!(object instanceof T.Mesh)) return;
      for (const material of [object.material].flat()) {
        if (material instanceof T.MeshStandardMaterial) materials.add(material);
      }
    });
  }
  const grain = grainMap();
  for (const material of materials) {
    if (seatMaterials.has(material.name)) {
      material.color.setHex(0xccced0);
      material.metalness = 0;
      material.roughness = 0.64;
      material.bumpMap = grain;
      material.bumpScale = 0.008;
    } else if (material.name === 'doors' || material.name === 'Torpeda') {
      adjustCabinAtlas(material);
      material.color.setHex(0xd4d3d2);
      material.metalness = 0;
      material.roughness = material.name === 'doors' ? 0.62 : 0.51;
    } else if (material.name === 'Tonel' || material.name === 'steering_wheel') {
      material.metalness = 0;
      material.roughness = 0.53;
    }
  }
}
