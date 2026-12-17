from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def render_garage(directory: Path) -> None:
    scene = bpy.context.scene
    directory.mkdir(parents=True, exist_ok=True)
    faces = {
        "North": (14, 4),
        "South": (14, 4),
        "East": (10, 4),
        "West": (10, 4),
        "Ground": (14, 10),
        "Ceiling": (14, 10),
    }
    scene.camera = scene.objects["Garage"]
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = str(directory / "garage.hdr")
    bpy.ops.render.render(write_still=True)
    with tempfile.TemporaryDirectory() as work:
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_depth = "16"
        for name, (width, height) in faces.items():
            scene.camera = scene.objects[name]
            for obj in scene.objects:
                if "surface" in obj:
                    obj.visible_camera = obj["surface"] == name
            scene.render.resolution_x = width * 168
            scene.render.resolution_y = height * 168
            path = str(Path(work) / (name.lower() + ".png"))
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            output = str(directory / (name.lower() + ".webp"))
            subprocess.run(["cwebp", "-quiet", "-q", "88", path, "-o", output], check=True)


if __name__ == "__main__":
    render_garage(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
