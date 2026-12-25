# blender-studio-public

Zero-AWS public repository for `$0.00` GitHub Actions (`4 vCPU / 15 GiB RAM` free unlimited runners) running **Blender 5.2.6 LTS** Cycles CPU renders.

## Pipeline
1. **Three.js Live Preview** — Instant browser orbit, cutaway framing, timing, and lighting lock (hard-surface / mechanical / anatomy cutaways).
2. **Stage 1 — Preflight Math (`~2s`)** — Automated camera framing (`world_to_camera_view`), silhouette separation, normal, and grounding checks.
3. **Stage 2 — Clay / Draft Playblast (`~45–90s`)** — Fast geometry, motion, and cut-pacing review before Cycles.
4. **Stage 3 — Look-Dev Proof (`~3–5 min`)** — Shader, metal/glass/SSS, and lighting proof.
5. **Stage 4 — Full Master Render** — Round-robin parallel `--step N` Cycles CPU render (`use_persistent_data=True`), uniform `bt709` FFmpeg encode, `ffprobe` + `ebur128` QC.

## Security Policy
- **Zero AWS accounts, IAM role ARNs, S3 buckets, API keys, or client-private assets** belong in this repository.
- Legacy AWS workflows and private assets stay in the private archive repository.
