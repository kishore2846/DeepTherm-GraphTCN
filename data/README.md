# DeepTherm Dataset Directory

The raw Apache Parquet cycling files are **excluded** from this public GitHub repository (via `.gitignore`) due to dataset size (~1.3 GB across 410 Parquet files, plus >15 GB of local pickle caches).

## Dataset Source and Metadata

This project uses the **Lithium-Ion Battery Pack Cycling Dataset with CC-CV Charging and WLTP/Constant Discharge Profiles**, published by researchers at Universitat Politècnica de Catalunya (UPC) via the CSUC CORA Repositori de Dades de Recerca (RDR):

- **DOI:** `10.34810/data2395`
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Full Documentation:** Included locally in `data/DeepTherm/Readme.txt` and `data/DeepTherm/MANIFEST.TXT`
- **Pack Hardware:** 36 Panasonic NCR18650B cylindrical cells arranged in 3P12S ($3 \times 12$) inside a PREBATEM 150L thermal chamber, instrumented with 72 TDK B57861S0103F045 10 kΩ NTC surface thermistors (top and bottom of each cell).

## Expected Local Directory Structure

To run training or data extraction pipelines locally, place the downloaded Parquet files inside `data/DeepTherm/`:

```text
DeepTherm-GraphTCN/
└── data/
    ├── README.md
    └── DeepTherm/
        ├── MANIFEST.TXT
        ├── Readme.txt
        ├── WLTP_Driving_cycle_reference.csv
        ├── Qtzl_Cycle_001_WLTP.parquet
        ├── ...
        └── Qtzl_Cycle_410_WLTP.parquet
```

The configuration file `src/config.py` automatically points `DATA_PATH` to `data/DeepTherm` relative to the project root. You may adjust `DATA_PATH` in `src/config.py` if storing the Parquet files on another drive.

## Reproducing Without Raw Data

All precomputed experimental metrics (`results/*.json`), publication plots (`visualization/outputs/*.png`), trained PyTorch model weights (`checkpoints/*.pth`), and the interactive Streamlit dashboard (`ui/app.py`) are included in the repository and work immediately without downloading the raw Parquet files.
