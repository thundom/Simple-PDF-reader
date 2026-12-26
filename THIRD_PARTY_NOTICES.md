# Third-party notices

Navo PDF Reader & Editor itself is proprietary; its terms are in `LICENSE`. The components below keep their own licenses, and the limits in `LICENSE` do not apply to them:

| Component | License | Source |
| --- | --- | --- |
| Python / Tkinter | PSF / Tcl-Tk licenses | https://www.python.org/ |
| pypdf | BSD-3-Clause | https://github.com/py-pdf/pypdf |
| pypdfium2 | Apache-2.0 OR BSD-3-Clause; PDFium and bundled dependencies have separate notices | https://github.com/pypdfium2-team/pypdfium2 |
| Pillow | HPND / Pillow license | https://github.com/python-pillow/Pillow |
| ReportLab | BSD-style | https://hg.reportlab.com/hg-public/reportlab/ |
| cryptography | Apache-2.0 OR BSD-3-Clause | https://github.com/pyca/cryptography |
| Requests | Apache-2.0 | https://github.com/psf/requests |
| keyring | MIT | https://github.com/jaraco/keyring |
| pyHanko, pyhanko-certvalidator | MIT | https://github.com/MatthiasValvekens/pyHanko |
| asn1crypto, oscrypto | MIT | https://github.com/wbond/asn1crypto |
| aiohttp | Apache-2.0 | https://github.com/aio-libs/aiohttp |
| tzdata | Apache-2.0 | https://github.com/python/tzdata |
| tzlocal | MIT | https://github.com/regebro/tzlocal |
| PyYAML | MIT | https://github.com/yaml/pyyaml |
| PP-OCRv6 small, text detection and recognition models (`assets/ocr`) | Apache-2.0 | https://github.com/PaddlePaddle/PaddleOCR |
| ONNX Runtime | MIT; bundled components have separate notices | https://github.com/microsoft/onnxruntime |
| NumPy, with OpenBLAS and the GCC runtime libraries | BSD-3-Clause; GCC Runtime Library Exception for the latter | https://github.com/numpy/numpy |
| PyInstaller (build tool) | GPL with distribution exception | https://pyinstaller.org/en/stable/license.html |

The optional AI assistant is not part of the program. When the user turns it on, it downloads llama.cpp (MIT, https://github.com/ggml-org/llama.cpp) with the LLVM OpenMP runtime (Apache-2.0 WITH LLVM-exception), and the model Qwen3.5 4B (Apache-2.0, https://huggingface.co/Qwen) in a quantised form made by Unsloth. Both run on the user's computer only and can be deleted in the AI panel.

The recognition models are the unchanged files `inference.onnx` of PP-OCRv6_small_det_onnx and PP-OCRv6_small_rec_onnx published by PaddlePaddle on Hugging Face, stored as `find.onnx` and `read.onnx`; `letters.txt` is the character list from the settings file of the second. Their license is in `assets/ocr/LICENSE`. ONNX Runtime can collect usage data in other builds; the program turns that off.

Binary builds include the dependency license files collected by `collect_licenses.py` and bundled component resources. Transitive dependencies retain their own licenses. LibreOffice is an optional separately installed program (MPL-2.0 and other component licenses); it is not bundled or relicensed by this project.

