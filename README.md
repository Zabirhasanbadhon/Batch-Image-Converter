# 🖼️ ZaBir-Batch Image Converter

<p align="center">
  <strong>A Modern Desktop Tool for Batch Image Processing</strong>
  <br>
  Convert · Resize · Compress · Rename
  <br><br>
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/GUI-Tkinter-FFCA28?style=for-the-badge&logo=windowsterminal&logoColor=black" />
  <img src="https://img.shields.io/badge/Image%20Processing-Pillow-00A98F?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=for-the-badge&logo=windows&logoColor=white" />
</p>

<p align="center">
  A powerful, dark-themed desktop application built with Python, Tkinter, and Pillow to convert, resize, compress, and rename hundreds of images in a single batch.
</p>

---

## ✨ Overview

**ZaBir-Batch Image Converter** is a feature-rich desktop utility designed to simplify image processing.

Instead of editing images one by one, you can import entire folders, configure conversion and optimization settings, preview the results, and process hundreds of images together.

Whether you're preparing images for websites, social media, presentations, or personal projects, this application provides an efficient workflow with detailed controls and a clean graphical interface.

**Original files are always protected.** Every processed image is saved to an output location without silently overwriting the source.

---

## 🚀 Key Features

### 📂 1. Smart Image Import

- Import individual images or entire folders.
- Optionally include nested subfolders.
- Automatically ignore duplicate files.
- Display image thumbnails and file information.
- View image name, format, file size, and dimensions.
- Optional drag-and-drop support with `tkinterdnd2`.
- Select multiple images using Ctrl + Click.

### 🔄 2. Multi-Format Conversion

Convert images between multiple popular formats:

| Format | Supported |
|---|---|
| PNG | ✅ |
| JPEG / JPG | ✅ |
| WebP | ✅ |
| BMP | ✅ |
| TIFF | ✅ |
| GIF | ✅ |
| ICO | ✅ |
| Same as Original | ✅ |

**Transparency handling:**
- Choose a background colour when converting transparent images to JPEG or BMP.
- Preserve transparency in supported formats.
- Animated GIF, WebP, and PNG files retain animation when the destination format supports it.
- If animation cannot be preserved, the application displays a warning and saves the first frame.

### 📐 3. Advanced Image Resizing

Resize images using multiple methods:

- Percentage-based resizing.
- Custom width and height with aspect ratio preservation.
- Fit within maximum dimensions without enlarging.
- Exact width and height resizing.
- Built-in resolution presets.

**Available resolution presets:**

| Preset | Resolution |
|---|---:|
| Full HD | 1920 × 1080 |
| HD | 1280 × 720 |
| Social Square | 1080 × 1080 |
| Standard | 800 × 600 |
| Small | 640 × 480 |

**Resampling algorithms:**
- LANCZOS
- BICUBIC
- BILINEAR
- NEAREST

### 📦 4. Image Compression & Optimization

Optimize images while controlling output quality.

| Format | Compression Options |
|---|---|
| JPEG | Quality, Optimize, Progressive |
| WebP | Quality, Lossless |
| PNG | Compression Level, Optimize |

Additional capabilities:
- Estimate output file sizes.
- Display actual processed file sizes.
- Compare original and converted sizes.
- Choose compression settings according to your needs.

### ✏️ 5. Batch Rename

Organize hundreds of image filenames using flexible renaming tools.

- Add filename prefixes.
- Add filename suffixes.
- Automatic numbering.
- Configure numbering start value and digit count.
- Find and replace filename text.
- Remove spaces.
- Convert filenames to lowercase or uppercase.
- Preview filenames before processing.
- Copy or rename original files without re-encoding.

### 👁️ 6. Image Preview

Compare original and processed images side by side.

- Original image preview.
- Converted image preview.
- File size comparison.
- Visual inspection before and after processing.

### ⚙️ 7. Presets & Settings

Customize your workflow with reusable configurations.

- Six built-in presets.
- Create and save custom presets.
- Store presets in JSON format.
- Manage application settings through a dedicated Settings page.
- Reset settings when needed.

**Example presets:**

| Preset | Purpose |
|---|---|
| High Quality PNG | Preserve image quality |
| Web Optimized JPEG | Prepare images for websites |
| Small WebP | Reduce file sizes |
| Social Media Images | Resize to 1080 × 1080 |
| HD Images | Resize to HD dimensions |
| Compressed Images | Optimize storage space |

### 📊 8. Dashboard & Processing Reports

Monitor your image-processing workflow.

- Dashboard with processing information.
- Batch progress tracking.
- Cancel ongoing processing.
- Estimated and actual output sizes.
- Generate and save processing reports.
- Review individual file results.

### ⚡ 9. Background Processing

Designed to remain responsive during large batch operations.

- Worker threads handle image processing.
- Thread-safe queue communicates results to the GUI.
- One failed image does not stop the entire batch.
- Original images remain untouched.
- Clear error reporting for failed files.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12+ | Core application development |
| Tkinter | Desktop graphical interface |
| Pillow (PIL) | Image processing and conversion |
| tkinterdnd2 | Optional drag-and-drop support |
| JSON | Presets and application settings |
| Threading | Background processing |
| Queue | Thread-safe communication |

---

## 🏗️ Application Workflow

```text
             ┌──────────────────────┐
             │       Launch App     │
             └──────────┬───────────┘
                        │
                        ▼
             ┌──────────────────────┐
             │   Import Images      │
             │ Files / Folders      │
             └──────────┬───────────┘
                        │
                        ▼
             ┌──────────────────────┐
             │  Select Images       │
             │  Preview & Details   │
             └──────────┬───────────┘
                        │
                        ▼
             ┌──────────────────────┐
             │ Configure Processing │
             │ Format / Resize      │
             │ Compression / Rename │
             └──────────┬───────────┘
                        │
                        ▼
             ┌──────────────────────┐
             │   Batch Processing   │
             │  Background Workers  │
             └──────────┬───────────┘
                        │
                        ▼
             ┌──────────────────────┐
             │   Save Output Files  │
             │      output/         │
             └──────────┬───────────┘
                        │
                        ▼
             ┌──────────────────────┐
             │  Generate Report     │
             └──────────────────────┘
```

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl + O` | Add Images |
| `Ctrl + Shift + O` | Add Folder |
| `Ctrl + A` | Select All |
| `Delete` | Remove Selected Images |

---

## 📁 Project Structure

```text
ZaBir-Batch-Image-Converter/
│
├── main.py
├── requirements.txt
├── README.md
│
├── data/
│   ├── presets.json
│   ├── settings.json
│   └── app.log
│
├── output/
│   └── processed_images/
│
├── tests/
│   ├── test_core.py
│   └── test_gui_smoke.py
│
└── .venv/
```

*The structure above is illustrative. Adjust it to match the actual project files and modules.*

---

## 🔧 Troubleshooting

| Problem | Solution |
|---|---|
| `No module named tkinter` | Modify the Python installation and enable `tcl/tk and IDLE`. On Linux, install `python3-tk`. |
| `No module named PIL` | Activate `.venv` and run `pip install -r requirements.txt`. |
| Window looks incorrect or cannot minimize | Set `"custom_titlebar": false` in `data/settings.json` or change it through Settings, then restart. |
| Blurry text on high-DPI screens | Adjust Windows High DPI settings for `python.exe` under Properties → Compatibility. |
| Some images cannot be imported | The files may be corrupted or unsupported. Check the import error dialog. |
| Output files are missing | Check the Output folder field and the Save next to originals setting. |
| Application behaves unexpectedly | Inspect `data/app.log`. Delete `data/settings.json` to reset application settings. |

---

## 🔒 Safety & File Protection

File safety is an important part of the application's workflow.

- Original images are never overwritten.
- Processed files are saved separately.
- Batch processing continues when an individual image fails.
- Animation loss is communicated when the selected output format cannot preserve animation.
- Transparency is handled explicitly instead of being silently discarded.
- Processing results can be reviewed through the saved report.

---

## 🚀 Future Improvements

Potential features for future versions:

- [ ] Image watermarking.
- [ ] Advanced image filters and effects.
- [ ] Automatic image format optimization.
- [ ] Custom output filename templates.
- [ ] More detailed processing analytics.
- [ ] Exportable PDF reports.
- [ ] More built-in image presets.
- [ ] Improved image comparison tools.

---

## 👨‍💻 Developer

**ZaBir Hasan**

Python Developer | Machine Learning Enthusiast | Desktop Application Developer

<p>
  <a href="https://www.zabirhasan.com">🌐 Website</a>
</p>

---

<p align="center">
  <strong>ZaBir-Batch Image Converter</strong>
</p>
