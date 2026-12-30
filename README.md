# BioCLIP 2, image part, for the browser

The image encoder of [BioCLIP 2](https://huggingface.co/imageomics/bioclip-2) by the Imageomics Institute, converted to ONNX, shrunk to 4 bits and cut into 8 parts that share one weights file. Each part is short enough for a phone's browser to run on its graphics chip with [ONNX Runtime Web](https://onnxruntime.ai).

The files are in [Releases](../../releases). An app downloads them from there, so published releases and their files must not be deleted or replaced. A new version gets a new release.

| File | Bytes | MD5 |
|---|---|---|
| bioclip-2.data | 193994752 | 4cbdf99b22f22390c5df2e1d4d9d58f9 |
| bioclip-2.8-0.onnx | 35206 | 608dcfb2427d5cb8ca342399b3405307 |
| bioclip-2.8-1.onnx | 33144 | 1604dff4c56d33f935c8caa195804764 |
| bioclip-2.8-2.onnx | 33144 | b1a2c337f24d89b37aeaf0c8ac6e2967 |
| bioclip-2.8-3.onnx | 33449 | 818cc84fc1f98674ca137cbe6ceb3e4b |
| bioclip-2.8-4.onnx | 33636 | 8de24657c256021f453952ce92fa0c47 |
| bioclip-2.8-5.onnx | 33639 | 3f95c5427b93a5ff14f5f6bb9ef2fb1f |
| bioclip-2.8-6.onnx | 33639 | bfd4d6bb1063deeda4f7612b5a64ee1d |
| bioclip-2.8-7.onnx | 34651 | b927940fd7576e8fbb0df773da357097 |

Licence: MIT, see LICENSE. The changes to the original are the conversion, the 4-bit weights and the split.
