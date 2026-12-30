# TileVision AI

**Visual inspection of magnetic tiles with PyTorch, FastAPI and React.**

TileVision AI helps an operator review a photograph, compare three candidate labels, and inspect which regions influenced the classifier. It stores the model output separately from the operator's assessment. The web interface is in French.

[Compliance audit in French](docs/audit.md) · [Validation log](docs/validation.txt) · [Video](docs/video_demo.webm) · [Scientific report source](docs/rapport.html) · [Presentation source](scripts/slides.py) · [Demonstration guide](docs/script_video_demo.md) · [Test-set audit](results/audit.json)

## Scientific improvement protocol

The [grouped, multi-seed experiment](experiments/grouped-v2/README.md) is complete. See the [verified results](experiments/grouped-v2/RESULTS.md), [per-seed metrics](experiments/grouped-v2/seed_metrics.csv) and [aggregate](experiments/grouped-v2/aggregate.json). All three runs in the [training workflow](https://github.com/essoktani-yazid/Industrial-Anomaly-Detection/actions/runs/52768409457) succeeded, and the frozen manifest and checkpoint hashes were verified before publication.

| Model | Test accuracy (mean ± sample SD) | Macro-F1 (mean ± sample SD) | Critical recall (mean ± sample SD) |
|---|---:|---:|---:|
| Weighted reference CNN | 37.97% ± 20.02 pp | 26.50% ± 7.87 pp | 19.05% ± 9.53 pp |
| Fine-tuned ResNet-18 | 97.25% ± 2.14 pp | 96.06% ± 2.76 pp | 90.48% ± 4.77 pp |

The predeclared seed-42 candidate has test accuracy 97.94%, macro-F1 96.63%, critical recall 90.48% (19/21), and ECE reduced from 5.96% to 1.71% with validation-only temperature fitting. The three seeds share one 194-image test set; variability is across training seeds, not independent datasets. Visual groups do not establish physical part/lot independence. The historical results below are for a different split and must not be directly compared with these scores. Launch the verified candidate explicitly with the commands in the experiment README; the historical default and deliverables remain separate until integration and documentation are finalized.

## Application screenshots

The captures below show the current React build and its implemented workflows. Each screenshot is stored in `docs/screenshots/`.

| Screen | Capture |
| --- | --- |
| **Home**<br>Overview of the inspection task, a real tile and an interactive Grad-CAM example. | ![TileVision AI home screen](docs/screenshots/01-home.png) |
| **Inspection**<br>Upload or drop a tile image and confirm its preview before inference. | ![Inspection screen with a real image preview](docs/screenshots/02-inspection.png) |
| **Results and Grad-CAM**<br>Prediction, confidence scores and overlay for a real critical-defect sample. | ![Inspection results with Grad-CAM and class scores](docs/screenshots/03-results.png) |
| **Dashboard**<br>Recorded inspections by class and active day, with processing-time summary. | ![Dashboard with recorded inspection statistics](docs/screenshots/04-dashboard.png) |
| **History**<br>Search and filter saved inspections, open a result or export the filtered rows. | ![Searchable inspection history](docs/screenshots/05-history.png) |
| **Model Lab**<br>Compare ResNet-18 and BaselineCNN with their test-set KPI values and per-class results. | ![Model Lab comparing both evaluated models](docs/screenshots/06-model.png) |
| **Model Playground**<br>Both models score the same real critical sample. The displayed predictions diverge. | ![Playground comparing real model predictions for the same image](docs/screenshots/06-playground.png) |
| **Swagger UI**<br>Interactive API documentation, including the comparison endpoint. | ![Swagger UI with the API endpoints](docs/screenshots/08-swagger.png) |

The application also includes interactive confusion matrices and learning-curve views in the Model Lab. Their captures are available in [docs/screenshots](docs/screenshots/).

## Architecture

```mermaid
flowchart LR
  U[Operator] --> UI[React + TypeScript]
  UI -->|Multipart image or JSON| P[Vite proxy or Nginx]
  P --> API[FastAPI]
  API --> V[Validation and RGB preprocessing]
  V --> M[PyTorch ResNet-18]
  M --> G[Scores and Grad-CAM]
  G --> API
  API <-->|Inspections and feedback| DB[(SQLite)]
  API -->|JSON, PNG or CSV| UI
  V -->|Comparison only| B[BaselineCNN and ResNet-18]
  B -->|Scores only| API
  T[Training and evaluation] --> C[Checkpoints and metrics]
  C -->|Load once at startup| API
```

| Layer | Tools |
| --- | --- |
| Web | React 18, TypeScript, Vite, Recharts and Lucide |
| HTTP and storage | Python 3.12, FastAPI, Pydantic, Uvicorn, SQLite |
| Learning | PyTorch, Torchvision, Pillow, scikit-learn, KaggleHub |
| Quality | Pytest, Vitest, Oxlint, Playwright, GitHub Actions |
| Packaging | Docker Compose, Nginx, npm lockfile |

## Run locally

### Prerequisites

Use Python 3.12, Node.js 24 with npm, and Git. CPU inference works without a GPU. The checkpoints and samples are included. Serving the application requires neither Kaggle credentials nor an ImageNet download.

For the assessed version extract the submission archive and open `TileVisionAI_ProjetDL/`. It contains the current work, including the local PDF, slides and video. The remote repository may contain an earlier revision until the changes are approved. The React interface lives in `frontend/src/main.tsx` with its assets in `frontend/src/styles/` and `samples/`. This is the React equivalent of the Python interface example in the brief.

Alternatively, clone a published revision and run commands from the project root.

```bash
git clone https://github.com/essoktani-yazid/Industrial-Anomaly-Detection.git
cd Industrial-Anomaly-Detection
```

### Install

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
```

Windows PowerShell users can activate the environment with `.venv\Scripts\Activate.ps1`. The full requirements include training and documentation dependencies. Use `backend/requirements.txt` for the API alone.

### Start the API

```bash
source .venv/bin/activate
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open [health](http://127.0.0.1:8000/health) and check that `model_loaded` is true. [Swagger UI](http://127.0.0.1:8000/docs) exposes the request and response schemas. Swagger UI 5.32.14 and its license notices are bundled in `backend/static/swagger` for offline use.

### Start React in another terminal

```bash
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [TileVision AI](http://127.0.0.1:5173). Select a sample, launch the inspection and inspect its saved result. Try `exemple_2.jpg` for a normal tile, `exemple_3.jpg` for an uneven surface and `exemple_1.jpg` for a break.

### Docker Compose option

Docker Compose was started and validated on macOS. The backend reported **Healthy**, the frontend was **Up**, `/health` returned HTTP 200 with `model_loaded: true`, and the loaded architecture was `resnet18_improved` (ResNet-18).

From the project root, run:

```bash
docker compose up --build -d
docker compose ps
curl --fail http://127.0.0.1:8000/health
curl --fail --head http://127.0.0.1:5173/
```

Open [TileVision AI](http://127.0.0.1:5173). Nginx forwards `/api/` requests to FastAPI. SQLite uses the named `inspections` volume. Follow startup logs with `docker compose logs --follow`, then stop the stack with `docker compose down`.

### Configuration and persistence

See [.env.example](.env.example). Export variables in the process environment before startup. Vite also reads `frontend/.env.local` at development or build time.

| Variable | Default | Purpose |
| --- | --- | --- |
| DATABASE_PATH | results/predictions.db | SQLite file created automatically |
| MODEL_PATH | models/best_model.pth | Trusted inspection checkpoint |
| BASELINE_PATH | models/baseline_model.pth | Optional reference network for the Playground |
| MAPPING_PATH / METRICS_PATH | models/class_mapping.json / models/metrics.json | Labels and recorded experiment |
| INFERENCE_DEVICE | cpu | PyTorch device |
| CORS_ORIGINS | localhost and 127.0.0.1 on port 5173 over HTTP | Comma-separated browser origins |
| VITE_API_URL | /api | Frontend API root without a trailing slash |

The API retains a PNG preview, optional Grad-CAM, filename, scores, timing and operator feedback. The existing predictions table is preserved. A separate table adds images to new records. Older rows may have no image. Local databases, uploads, environment files and build directories are excluded from version control. The application is designed for a trusted local workstation and has no user authentication.

## Dataset and scientific protocol

[Magnetic Tile Surface Defects on Kaggle](https://www.kaggle.com/datasets/alex000kim/magnetic-tile-surface-defects) provides 1,344 surface photographs in six folders. We excluded all 1,344 PNG segmentation masks. The source categories describe appearance. **The team defined the following severity mapping for this exercise.** It has not been validated against measured part strength or a production inspection standard.

| Target | Source folders | Train | Validation | Test | Total |
| --- | --- | ---: | ---: | ---: | ---: |
| `etat_normal` | MT_Free | 666 | 143 | 143 | 952 |
| `defaut_superficiel` | MT_Blowhole, MT_Fray, MT_Uneven | 174 | 38 | 38 | 250 |
| `defaut_critique` | MT_Crack, MT_Break | 100 | 21 | 21 | 142 |
| **Total** | **6 categories** | **940** | **202** | **202** | **1,344** |

The split uses two stratified draws on the original six categories with seed 42. [The manifest](results/split.csv) records filenames, source classes, targets, MD5 fingerprints and partitions. Exact duplicates were checked before splitting. The replay also found 1,344 distinct decoded images. Related views can still cross partitions.

**Exploratory similarity audit.** [Pair screening](results/similarity.csv) lists 431 cross-partition pairs whose grayscale Pearson correlation exceeds 0.99 after bilinear resizing to 32 × 32. Requiring correlation above 0.50 on high-pass details (224 × 224 minus a Gaussian blur of radius 3) flags 89 pairs. These include 41 distinct test images close to training or validation. These heuristic thresholds cannot identify a physical part. Keeping the frozen predictions for the other 161 test images yields 157 correct, macro-F1 0.9512 and 14/16 critical cases detected by ResNet-18. BaselineCNN scores 117/161, macro-F1 0.2806 and 0/16. This post-hoc subset cannot replace a new split by physical part or lot.

### Deep learning methodology

- **Shared input path.** Convert to RGB, resize directly to 224 × 224 with bilinear interpolation, scale to [0, 1], and standardize with ImageNet means (0.485, 0.456, 0.406) and standard deviations (0.229, 0.224, 0.225). Training alone adds horizontal and vertical flips, ±15° rotation and brightness and contrast changes up to 15%.
- **BaselineCNN.** Three convolution blocks with 32, 64 and 128 channels, global average pooling and a dense classifier. Adam, learning rate 0.001, unweighted cross-entropy, 16 epochs.
- **ResNet-18.** ImageNet initialization, a 128-unit head and dropout of 0.4 and 0.3. Four warm-up epochs with frozen backbone parameters and updating BatchNorm statistics precede 20 fine-tuning epochs with AdamW, learning rates of 0.00015 and 0.0005 for the backbone and head, cosine decay and gradient clipping. Class weights of 0.4705, 1.8008 and 3.1333 come from training only. Label smoothing is 0.03.
- **Selection.** Batch size 32. The improved model reached its best validation macro-F1 of 0.9621 at epoch 21. Ties use critical recall and then loss. No test sample is used to choose the checkpoint.

### Reproduce the evaluation

The original training run used PyTorch 2.16 on MPS. The CPU replay used PyTorch 2.15 and Torchvision 0.29.2 on Python 3.12. [Training metadata](models/metrics.json) and [replay metrics with checkpoint SHA-256 digests](results/audit.json) are separate.

```bash
python -m scripts.evaluate
```

The script looks for `data/magnetic-tile-surface-defects/MT_*/Imgs`, the local KaggleHub cache or the version 1 download. Supply `--data-dir /path/to/dataset` to use an existing directory containing the six `MT_*` folders. Follow Kaggle's access instructions if authentication is requested. The script checks the manifest, mapping counts, class weights, sample bytes, test metrics, validation macro-F1 and comparison CSV. It exports misclassified images, Grad-CAM overlays and the exploratory similarity audit. For the recorded weighted test loss, preserve batches of 32 and average the batch losses by batch size. Test loss uses class weights on ResNet-18 without the training label smoothing. CPU timing is a historical benchmark.

The original run only retained a PNG of the curves, epoch counts and best scores. Model Lab switches between the original loss and validation panels and allows zooming and locating epochs. It never estimates individual scores from pixels. Future runs of `train.py` save the numeric series in `models/metrics.json` for interactive plotting.

For a fresh training experiment, use a separate working copy because training replaces the checkpoints, samples, plots and metrics. The first run needs pretrained ImageNet weights in cache or network access.

```bash
python train.py --batch-size 32 --baseline-epochs 16 --warmup-epochs 4 --finetune-epochs 20
jupyter notebook notebooks/entrainement_evaluation.ipynb
```

## Test-set performance

| Model | Accuracy | Macro-F1 | Critical recall | Critical precision | Mean CPU inference¹ |
| --- | ---: | ---: | ---: | ---: | ---: |
| BaselineCNN | 70.79% | 0.2763 | 0.00% | 0.00% | 3.98 ms |
| ResNet-18 | 97.52% | 0.9573 | 90.48% | 95.00% | 10.93 ms |

¹ Original model-only benchmark. The UI reports the current inference time and processing duration separately. [Comparison CSV](results/comparison.csv) · [Learning curves](results/training_curves.png).

![Confusion matrices on the same 202 images](results/confusion_matrix.png)

The unweighted baseline predicted the majority label in all 202 cases. Normal tiles dominate the training set. Averaging spatial features may also suppress small local cues. The comparison changes architecture, initialization and loss together, so it cannot establish which change caused the gain.

ResNet-18 got 197 cases right. It classified two superficial defects as normal, one as critical, and **two critical breaks as normal**. A critical recall of 19/21 leaves substantial uncertainty about performance on another production line.

## Explainability and failure analysis

Grad-CAM weights the last residual block's features by the spatial mean of the predicted logit's gradients. The colored overlay highlights features supporting that prediction. It does not trace defect boundaries or demonstrate physical causality.

| Critical test image | Grad-CAM for the incorrect normal prediction | Normal score |
| --- | --- | ---: |
| ![Break A](results/errors/exp1_num_98080.jpg) | ![Grad-CAM A](results/errors/exp1_num_98080.png) | 79.54% |
| ![Break B](results/errors/exp3_num_116981.jpg) | ![Grad-CAM B](results/errors/exp3_num_116981.png) | 76.96% |

The [full error gallery](results/errors/) covers all five mistakes. The 85% review flag is a UI heuristic. Softmax scores are uncalibrated. Human review remains necessary even for high scores.

## HTTP API

| Method | Path | Result |
| --- | --- | --- |
| GET | /health | Server and model availability |
| GET | /model-info | Architecture, limitations, preprocessing, metrics and class definitions |
| POST | /predict | Multipart `file`, optional `include_gradcam=false`, saved prediction and ID |
| POST | /compare | Same multipart image for both networks, no history writes, 503 if comparison is unavailable |
| GET | /history | Paginated summaries with `q`, `label`, `start`, `end`, `limit`, `offset` |
| GET | /history/{id} | Detail with stored images when available |
| PUT | /history/{id}/feedback | `status`, optional `comment` and required `true_class` for an incorrect prediction |
| GET | /stats | Counts, active days and average processing duration |
| GET | /export.csv | All filtered records or a single `id` |
| GET | /assets/{name} | Allowlisted examples, plots and reference overlay |

```bash
curl -F 'file=@samples/exemple_1.jpg' 'http://127.0.0.1:8000/predict?include_gradcam=false'
curl 'http://127.0.0.1:8000/history?label=defaut_critique&limit=10'
```

Supported files are JPEG, PNG, WebP, BMP and TIFF up to 10 MiB, 12 megapixels and 8,192 pixels per side. Validation errors return JSON with a `detail` field. Typical codes are 400 for unreadable data, 415 for incompatible formats, 422 for missing fields, 404 for unknown records and 500 for unavailable inference.

## Repository map

```text
backend/        ASGI entry point, routes, schemas, inference, transforms and SQLite
frontend/       React pages, shared components, typed API client and Vitest cases
models/         Two checkpoints, label mapping and training metrics
notebooks/      Training and evaluation notebook
scripts/        Evaluation, Chromium integration, report and slide generators
tests/          FastAPI regression and persistence tests
samples/        Three real test images
results/        Split manifest, evaluation audit, plots and error gallery
docs/           React screenshots, editable report source and video guide
.github/        Automated quality checks
```

## Verification

Run from the repository root with the Python environment active.

```bash
python -m pytest -q
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python -m playwright install chromium
python -m scripts.browser
python -m scripts.browser --http
docker compose config --quiet
```

The browser checks the built React application, the real PyTorch models, temporary SQLite data, CSV downloads, invalid files, connection failures and responsive layouts. Use `python -m scripts.browser --http --screenshots` to refresh the browser captures. The plain command uses an ASGI test client. The 19 December validation passed 21 Pytest and 13 Vitest cases, lint, type checking, production build, both Chromium transports and Compose configuration. See the [command output](docs/validation.txt). The [CI workflow](.github/workflows/checks.yml) also starts Uvicorn and Vite for a live proxy smoke test. A workflow definition alone does not establish a passing CI run.

## Documentation and demonstration

The React interface, [French report](docs/rapport.html) and [slide generator](scripts/slides.py) share the [light theme](frontend/src/styles/theme.css). The web interface and PDF use local [Inter fonts](frontend/src/styles/fonts). Install the supplied fonts on the computer used to present the slides to avoid font substitution in PowerPoint.

After installing the Python dependencies and Playwright Chromium, run the generators from the repository root. They use the committed screenshots, metrics and Grad-CAM images. No training run is required.

```bash
python -m scripts.report
python -m scripts.slides
python -m scripts.demo
```

The submission includes `rapport.pdf` (12 pages), `presentation.pptx` (10 editable slides) and a [2 min 18 s WebM walkthrough](docs/video_demo.webm) assembled from a real Chromium session with French on-screen captions and no audio. The [demonstration guide](docs/script_video_demo.md) includes the timeline and a real HTTP 400 example. The generated PDF and PPTX are ignored by Git and included explicitly in the assessment archive.

## Limitations and future work

The data cover a narrow range of materials and lighting conditions. Resizing may obscure thin cracks. Useful next experiments include independent production lots, severity labels reviewed by domain specialists, probability calibration on validation data and segmentation using the excluded masks. A shared deployment would also need access controls and a retention policy for photographs and feedback.

## Team

Master in Distributed Systems and Artificial Intelligence (SDIA) · Deep Learning and Machine Learning integration project.

**Imane Mekkaoui · Yazid Essoktani · Ahmed Douyry**

## References and acknowledgements

- Huang, Qiu and Yuan. [Surface defect saliency of magnetic tile](https://doi.org/10.1007/s00371-018-1588-5). We thank the [dataset authors](https://github.com/abin24/Magnetic-tile-defect-datasets.) and the [Kaggle mirror maintainer](https://www.kaggle.com/datasets/alex000kim/magnetic-tile-surface-defects).
- He et al. [Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385), CVPR 2016.
- Selvaraju et al. [Grad-CAM: Visual Explanations from Deep Networks via Gradient-Based Localization](https://arxiv.org/abs/1610.02391), ICCV 2017.
- Academic supervision by Prof. Asmae Ouhmida.
