# Scale fixture recipe

`make_scale.py` deterministically generates the 50,000-label file
(25,000 double-labeled tasks) into `~/workspace/tmp/` — the generated
file is never committed. Expected counts: agreement
22,500/25,000, kappa ≈ 0.8500000001, alpha ≈ 0.8500030.
