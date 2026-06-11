import os
from rembg import remove
from PIL import Image

input_dir = "imgs/2"
output_dir = "imgs/output/2"

os.makedirs(output_dir, exist_ok=True)

for file in os.listdir(input_dir):
    if file.endswith((".jpg", ".png", ".jpeg")):
        input_path = os.path.join(input_dir, file)
        output_path = os.path.join(output_dir, file.split('.')[0] + ".png")

        image = Image.open(input_path)
        output = remove(image)

        output.save(output_path)

        print(f"{file} 抠图完成")