# Heart rate from AirPods IMU: research result

Script: `scripts/hr_research.py` (numpy/scipy only). Run:
`/Users/hugobefort/dev/hackathon_alan/.venv/bin/python scripts/hr_research.py`

## Update: second clean capture (133230)

`airpods_20261128_133230.csv` (60 s, 50 Hz, all `loc` = 2 so one earbud, no gaps, seated; reference assumed 63-67 BPM, not measured). Left/right interleaving is therefore not the cause of the noise. The script now includes it and one extra method, (a) on a fixed gyro-y (`ry`) channel. Share of windows within 5 BPM of 65 (10 s / 20 s windows):

| Method | 131848 | 133230 | 131238 (noisy) | 131505 (noisy) |
|---|---|---|---|---|
| (a) envelope+autocorr, strongest channel | 91 / 80 | 64 / 60 | 0 / 0 | 27 / 20 |
| (a) envelope+autocorr, fixed `ry` | **100 / 100** | **82 / 100** | 9 / 0 | 45 / 80 |
| (b) PCA fusion | 36 / 60 | 64 / 80 | 18 / 20 | 36 / 20 |
| (c) harmonic sum on envelope | 45 / 20 | 82 / 80 | 27 / 20 | 36 / 20 |
| (d) paper front end (>3.25 Hz) | 0 / 0 | 36 / 40 | 27 / 20 | 27 / 40 |

Only (a) on `ry` reaches 80 percent on both clean captures at both window lengths. The "strongest channel" rule from the first run does not hold up (64 / 60 on the new capture). The harmonic-sum method on the envelope reaches 82 / 80 on the new capture but only 45 / 20 on the first, so it is not consistent either. On the new capture, whole-capture estimates of most methods land at 64-71 BPM, which is a sign there is a real periodicity near the reference, but the reference is unmeasured.

Updated verdict: **GO for seated, still, clean captures only, using the `ry` envelope autocorrelation. NO-GO for anything noisy**: on the two noisy captures the same method gets 9 / 0 and 45 / 80. The `ry` choice was made after looking at these two captures, and there is no held-out data, so a pass here is weak evidence. Per-channel scores swing a lot between captures (on 133230: ax 36 / 20, rz 45 / 40, ry 82 / 100), so which axis works may depend on the day or the ear fit. Do not show it as a live heart-rate number without a Garmin check and a stillness gate (the backend already reports `still_seconds`).

The EarCardio repo ships no trained weights and no dataset, so the paper's model was not run (method (d) is the classical front end only).

## Verdict on the first capture alone (earlier run)

**Single-capture result: GO (technically). Product verdict: NO-GO for a live demo claim.**

One method reaches the 80 percent bar on the clean capture `airpods_20261128_131848.csv`
(seated, 60 s, 50 Hz, Garmin Venu 2 reference 63-67 BPM, target 65 +/- 5):

| Method | 10 s windows (11) | 20 s windows (5) |
|---|---|---|
| (a) 5-25 Hz band-pass, Hilbert envelope, 0.7-3 Hz autocorrelation, strongest channel | **91 %** (10/11) | **80 %** (4/5) |
| (a) same, norm of 6 channel envelopes | 9 % | 40 % |
| (b) norm fusion of 6 channels, then (a) | 55 % | 40 % |
| (b) PCA fusion of 6 channels, then (a) | 36 % | 60 % |
| (c) harmonic-sum spectrum, PCA fused, 0.7-12 Hz | 9 % | 20 % |
| (c) harmonic-sum spectrum on the envelope | 45 % | 20 % |
| (c) harmonic-sum, per-channel spectra | 9 % | 40 % |
| (d) paper front end approximation (>3.25 Hz) | 0 % | 0 % |

Per-window BPM for every method is printed by the script.

Why this does not support a live claim:
- The 91 % method fails on the two noisier captures: 0 % (131238) and 27 % / 20 % (131505) of windows within 5 BPM of 65. Their reference HR is unknown (assumed similar), so those numbers are a rough check, not proof of failure.
- Only one capture, one person, one rest state, 11 overlapping windows (hop 5 s, so they are not independent). 1 window = 9 points.
- The best configuration was found by looking at this capture. Single-channel results on it vary widely (accel az 91 %, gyro ry 100 %, ax 27 %, ay 18 %), which shows how much depends on picking the right axis. The "strongest channel" rule is automatic (highest 5-24 Hz std) but was not validated elsewhere. That is the overfitting risk.
- Autocorrelation range 42-180 BPM with a +/-5 window around 65 is not a rare target; some agreement can happen by chance.
- The 4/5 result on 20 s windows is at the threshold with only 5 windows.

Recommendation: keep HR typed from the Garmin (as `docs/LIVE_CONTRACT.md` says). Treat the estimator as an experiment. To believe it, record several more seated captures with a simultaneous Garmin reading, freeze the method, then test.

## What the paper (EarCardio, MobiCom 26) says

Read from `docs/Ke.Sun_MobiCom26_EarCardio.pdf` (text extracted with pdftotext):
- **Sampling rate**: COTS earbuds give about 25 Hz IMU (AirPods Pro nominal 25 Hz, 40 ms gaps; unreliable, with missing samples at multiples of 40 ms). Their pipeline runs at 25 Hz and reconstructs a 100 Hz SCG. Our Mac stream is 50 Hz, double theirs.
- **Preprocessing**: timestamp-based gap detection and interpolation to a uniform rate; 0.5 Hz high-pass for respiration; stationary wavelet transform (N=5, J=2 at 25 Hz) that keeps content above fs/2^(J+1) = 3.25 Hz, since body motion is below 2 Hz and BCG peaks above 3 Hz.
- **Fusion**: multi-axis, all 6 axes (3 accel, 3 gyro). SNR varies per axis (AirPods Y axis about 18.2 dB best, X about 10.0 dB worst) and per subject, so the useful axis differs between people. This matches our per-channel spread.
- **Method**: a neural network (5 s, 6-axis input; transformer, trained on 100 subjects plus synthesized motion data) outputs a clean SCG waveform; HR and IBI come from that. The Hilbert envelope appears in their loss weighting, not as a stand-alone HR method. There is no simple classical estimator in the paper, and I did not reproduce the network. So (d) above is only the classical front end, not their method.
- **Conditions**: participants seated, right earbud, audio disabled, ANC mode, ear tip fit tested, 100 people; HR ground truth from a Polar H10 chest strap. They report HR error under 2 % while sitting or moving the head and under 10 % walking. Motion (nodding, walking) dominates the heartbeat signal by orders of magnitude.
- **Data path**: they read raw IMU through the iOS API. Our bridge uses `CMHeadphoneMotionManager` device motion (`userAcceleration`, `rotationRate`), which Apple pre-processes (gravity removed, likely filtered), so it may not match the raw IMU they used. This is an assumption I could not check.
- The EarCardio repo (github.com/fuyongjian/EarCardio) was not accessible from here; nothing in this doc comes from it.

## Caveats
- Reference HR is a range (63-67) from a wrist watch, not beat-to-beat.
- Windows overlap 50 %.
- Parameters (band 5-25 Hz, 0.7-3 Hz envelope low-pass, 4th-order Butterworth) were chosen a priori from the task brief, but the choice of "best channel" among variants was made after seeing results on the clean capture.
