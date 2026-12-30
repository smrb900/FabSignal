# FabSignal browser edition

[Launch online](https://fabsignal.samir-bayramzada.chatgpt.site) or extract FabSignal.zip and open FabSignal.html. A modern browser with JavaScript enabled runs the same dashboard offline. The HTML contains public SECOM data and checked-in experiment outputs. The app keeps edits in tab memory. CSV exports preserve worksheet values. The offline app button downloads a clean copy without your entries.

From the repository root with the Python environment installed, rebuild the standalone file with

```sh
.venv/bin/python web/build.py /tmp/FabSignal.html
.venv/bin/python web/verify.py
```

Verification also requires Node.js. It checks both ANOVA designs, all three chart types on S001 and the three saved E01 screening decisions record by record. To update a release, zip the resulting FabSignal.html as web/FabSignal.zip and deploy the same HTML as index.html.

Screening uses precomputed scores on the E01 holdout. The 444 chart signals use training-only limits and monitoring begins after the first 940 observations. The practice chamber is synthetic. The cost comparison uses the Phase 4 decisions. The rolling validation panel presents Phase 5 summaries. The worksheet implements a single sequential and a single randomized block plan per tab. Normalized costs and historical review volumes do not estimate production savings.
