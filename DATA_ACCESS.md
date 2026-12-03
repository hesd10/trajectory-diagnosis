# Optional evidence packages

The code repository contains no videos and no bulk frame collection. The eleven source PNGs in `data/paper_evidence/images/` illustrate the paper's three visual cases. All report text, judgments and small numerical tables needed for the default offline commands are included.

`DATA_PACKAGES.json` lists the separately archived evidence packages and their byte sizes and SHA256 values. The current manifest lists 26 packages totaling 5,774,865,353 bytes. **Their public download URLs have not been registered yet.** A null URL is an availability status, not a working link. Publishing the code archive does not publish these data packages.

## Optional checks with local evidence packages

Place the required packages in a directory outside this repository. Only when you already have those files, run:

```bash
python -X utf8 reproduce_all.py --with-evidence --packages /path/to/data_packages
python -X utf8 release_data.py --packages /path/to/data_packages --group formal_inputs --case C001 --destination /path/to/restored_case
```

The evidence-enabled command additionally checks original arrays, inputs, source evidence and cost receipts. The default `python -X utf8 reproduce_all.py` still builds the locked numerical results and figures without these packages; it includes the direct-VLA probe result from hash-checked locked measurements, while its external-array check is explicitly marked as not requested. Table 14 provenance records the distinction.

For a fixed-evidence diagnosis rerun, the actual sampled frames, tool images and text records can serve as model input without decoding the entire video. Reference construction and the historical active-evidence experiment have broader evidence access, documented by their own manifests. Keep those inputs separate when reproducing each procedure.

## Manifest format

`DATA_MANIFEST.json` is a small index referencing ordered JSON shards under `data_manifests/`. Together they retain all 171,405 original entries, including every path, source identity, hash, transformation and package mapping. No records were removed to reduce file size. Use `manifest_io.load_manifest()` or `release_data.DataStore` to read the index and verify shard hashes. The original 113,961,641-byte single JSON was split because it exceeded the ordinary Git single-file limit.

Raw videos and bulk data are excluded by `.gitignore`. Complete source archives remain separate; adding a few illustrated cases does not substitute for making the experimental inputs available.
