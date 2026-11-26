# Physics-informed Sentinel-2 biophysical retrieval in Bagré

Independent learning project by Ibrahim Kabore (November 2026). PROSPECT-D and FourSAIL radiative transfer, machine-learning inversion, uncertainty and transferability in Burkina Faso.

![QGIS retrieval map](qgis/Bagre_PROSAIL_2021.png)

## Research question

Can a model trained on physically simulated canopy spectra retrieve LAI, leaf chlorophyll (Cab) and direct-beam fAPAR from Sentinel-2, and how sensitive is it to shifts in canopy and soil parameters?

## Methods

* PROSAIL 2.0.5: 400–2500 nm reflectance, approximate Gaussian responses for nine Sentinel-2 bands and three geometry features. Direct-beam fAPAR uses uniform PAR weighting, Lambertian soil and a model energy balance; it is not operational MODIS FPAR.
* Latin hypercube sampling: 6,000 simulated canopies with reflectance noise, plus 600 shifted simulations (brighter soil and steeper leaves). Training 3,600, validation 900, calibration 600, test 900. Select RF or histogram gradient boosting on validation RMSE. Estimate split-conformal marginal intervals on independent calibration samples.
* Apply the selected models to a single Sentinel-2 L2A scene dated 16 April 2021 (T30PYT), on a 20 m grid, using conservative cloud masking, WorldCover cropland, NDVI eligibility and a spectral-support heuristic. Compare retained LAI means with quality-filtered MODIS LAI samples on a 500 m grid.

## Results

| Target | Selected model | Synthetic R² | Shifted R² | Synthetic RMSE | Shifted RMSE | 90% interval coverage, synthetic / shifted |
|---|---|---:|---:|---:|---:|---:|
| LAI (m²/m²) | RF | 0.730 | 0.165 | 0.900 | 1.530 | 88.0% / 65.0% |
| Cab (µg/cm²) | HGB | 0.774 | 0.416 | 9.556 | 15.445 | 89.1% / 66.7% |
| Direct fAPAR | HGB | 0.931 | 0.632 | 0.057 | 0.138 | 89.1% / 42.3% |

15,550 of 17,480 eligible satellite pixels were within spectral support (88.96%). Mean mapped LAI = 1.420, Cab = 38.143 µg/cm², direct fAPAR = 0.495. At ≥50% support, 20 paired 500 m cells yielded LAI RMSE 0.403 m²/m², bias +0.255 and Pearson r = 0.165 against MODIS. At ≥70% support only three cells remained, insufficient for inference. These are product-agreement statistics, not field-validation metrics.

## Reproduce on CPU Colab

1. Create `MyDrive/Bagre_PROSAIL` and copy `code/` and `notebooks/` into it. Run notebooks 01–06 sequentially. Their first cells install compatible packages and mount Drive; restart the session if prompted.
2. For notebooks 05–06, replace `YOUR_EARTH_ENGINE_PROJECT_ID` with your own registered Earth Engine Cloud project ID and authenticate. No GPU or high RAM is needed.
3. Generated LUTs, models, rasters and figures are saved to Drive. The `results/` directory contains numerical outputs from the completed run. Open `qgis/Bagre_PROSAIL_2021.qgz` with its relative `rasters/` folder intact; the layout is also included as PDF and PNG.

## Limitations

No independent field observations. Synthetic inversion accuracy and interval coverage do not establish real-world accuracy. Soil and leaf-angle shifts substantially weaken performance. Gaussian band approximations, model structural assumptions, mixed pixels, different spatial/temporal support, and retrieval-domain mismatch can contribute to disagreement. A spectral support mask indicates similarity to training spectra, not reliable physical retrieval. MODIS LAI is another modeled product, not ground truth; Cab and fAPAR lack an independent reference.

## Data and software

* [PROSAIL Python package](https://github.com/jgomezdans/prosail)
* [Sentinel-2 surface reflectance](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED)
* [MODIS MOD15A2H](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD15A2H)
* [ESA WorldCover 2021](https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200)
