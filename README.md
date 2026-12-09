# Sapienauthix Sentinel: Continuous Edge Behavioral Biometrics

> **Website** [Visit Sapienauthix Website](https://your-sapienauthix-website-link.com) *(Replace with your live URL)*

![dfdsf](6.png)


---

## Executive Summary & Problem Statement

Modern endpoint security relies heavily on **point-in-time authentication** (passwords, MFA, hardware keys, fingerprint readers, and facial recognition). Once a user authenticates at login, the session typically remains implicitly trusted for hours—leaving active workstations exposed to unattended workstation takeovers, session hijacking, and insider threats.

Earlier behavioral biometrics systems generally struggled in enterprise environments due to three core engineering bottlenecks:
1. **High False Rejection Rates (FRR) from Intra-User Drift:** A user typing while fatigued, stressed, or holding a beverage in one hand often experiences a **20%–40% drop in raw typing speed**. Classifiers trained on static millisecond thresholds frequently misclassify normal physiological drift as an intrusion.
2. **Baseline Poisoning on Shared Endpoints:** In real workplaces, coworkers assist at desks, IT administrators perform maintenance, and non-human noise (key mashing or sustained key-holds) occurs. Unfiltered continuous learning ingests this contamination, degrading model accuracy over time.
3. **Cloud Latency & Privacy Liability:** Streaming raw keystroke telemetry to external APIs introduces network round-trip latency and creates keylogging and data-compliance risks.

**Sapienauthix Sentinel** is designed as an **on-device, post-login session shield** targeting sub-10ms local edge inference without transmitting raw keystroke logs off the host machine.

---

## Quantitative Benchmarks & Architectural Parameters

In academic and commercial keystroke dynamics benchmarks, single-model fixed-text classifiers (such as Euclidean or basic neural detectors evaluated on the CMU Keystroke Dynamics Benchmark) typically report Equal Error Rates (EER) between **9.6% and 17.1%**, while commercial multi-sample typing biometrics platforms generally target False Acceptance Rates (FAR) and False Rejection Rates (FRR) in the **0.4% to 4.0%** range depending on risk thresholds.

The table below outlines the target operating parameters and design assumptions for Sapienauthix Sentinel compared to legacy single-shot approaches (exact thresholds vary by deployment configuration and hardware polling rates):

| Metric / Parameter | Legacy Single-Shot Models | Sapienauthix Target Architecture | Engineering Mechanism |
| :--- | :--- | :--- | :--- |
| **Evaluation Window** | 8–16 chars (single password) | **30–50 keystrokes** (rolling stream) | Overcomes short-string entropy limits |
| **Edge Inference Latency** | 50ms–300ms (Cloud API) | **< 10ms** (local CPU target) | Lightweight serialized ensemble (`_brain.pkl`) |
| **Speed Drift Tolerance** | Degrades past ~15% speed shift | **~35%–40% speed variance** | Proportional digraph ratios over raw timestamps |
| **Profile Update Gate** | Unfiltered (100% ingestion) | **> 85% confidence threshold** | Prevents coworker/IT/noise baseline poisoning |
| **Lockout Trigger Threshold** | Binary single-event fail | **Score decay from 100 to <= 0** | Leaky-bucket accumulator reduces false lockouts |
| **Telemetry Egress** | External cloud logging | **0 bytes (local execution)** | On-device inference; no external log transmission |

---

![desdd](sapienauthix2.png)

## Core Technical Innovations

### 1. Speed-Invariant Relative Rhythm Normalization
Rather than relying solely on raw millisecond values, `1_data_collector.py` and `2_model_builder.py` extract four micro-timing dimensions from OS-level `KeyDown` and `KeyUp` events and convert them into normalized neuromotor ratios:
* **Dwell Time (Hold Duration):** $D_i = T_{\text{up}_i} - T_{\text{down}_i}$
* **Flight Time (Down-to-Down Latency):** $F_i = T_{\text{down}_{i+1}} - T_{\text{down}_i}$
* **Inter-Key Gap (Up-to-Down Latency):** $G_i = T_{\text{down}_{i+1}} - T_{\text{up}_i}$
* **Proportional Motor Ratios:** Computes $\frac{F_i}{D_i}$ across consecutive digraphs and trigraphs. Even when fatigue or distraction slows absolute typing speed by ~30%, the proportional timing ratio governed by a user's neuromuscular rhythm remains far more consistent than raw timestamps.
* **Statistical Outlier Sanitization:** Applies **Interquartile Range (IQR)** and **Median Absolute Deviation (MAD)** filtering to strip involuntary thinking pauses (>1,500ms) and non-human key-holds prior to model training and inference.

### 2. Hybrid Spatial-Temporal Ensemble (`_brain.pkl`)
To balance immediate anomaly sensitivity with sequence-level stability without GPU overhead, Sapienauthix trains a tri-layer local ensemble:
* **XGBoost Classifier:** Captures non-linear feature interactions across high-dimensional dwell/flight vectors and digraph ratios.
* **Support Vector Machine (SVM):** Establishes tight decision boundaries around the user's baseline neuromotor feature space to isolate structural deviations.
* **Hidden Markov Model (HMM):** Models sequential state transitions across continuous typing streams, evaluating temporal typing cadence rather than treating keystrokes as isolated events.

### 3. Stateful Rolling-Window Confidence Accumulator (Leaky Bucket)
To reduce workplace false positives (such as taking a sip of coffee, typing one-handed, or brief posture shifts), `3_sentinel.py` replaces binary pass/fail checks with a continuous **Session Confidence Buffer (0–100 scale)**:
* **Initial State:** Authenticated session starts at `100` points.
* **Anomalous Window ($P_{\text{anomaly}} > 0.80$):** Deducts `-15` points per 30-keystroke window. Isolated interruptions drop the score to `70–85` without locking the user out.
* **Verified Window ($P_{\text{anomaly}} \le 0.80$):** Replenishes `+2` points per normal window, recovering smoothly once normal typing resumes.
* **Remediation Trigger (`score <= 0`):** Sustained anomalous typing over multiple consecutive windows depletes the buffer to zero, executing `enx.bat`.

### 4. Gated Online Learning & Day-1 Hybrid Defense
* **Anti-Poisoning Gate (>85% Confidence):** If a coworker types on the machine or non-human key mashing occurs, the confidence score drops sharply. Any window scoring below **85% match confidence** is quarantined from baseline adaptation—preventing profile corruption while escalating security checks.
* **Day-1 Zero-Shot Protection:** Prior to full user-specific calibration (first ~500–1,000 keystrokes), heuristic rules and population-level priors filter out synthetic keystroke injection, automated macros, and non-human dwell patterns from initial deployment.

---

## System Architecture Pipeline

    [OS Low-Level Input Hook] ──► Microsecond KeyDown / KeyUp Telemetry Stream
              │
              ▼
    [Heuristic & IQR/MAD Filter] ──► Rejects key-holds (>1.5s), mashing & thinking pauses
              │
              ▼
    [Feature Vectorizer] ──────────► Dwell, Flight, Up-Down & Speed-Invariant Rhythm Ratios
              │
              ▼
    [Tri-Layer Edge Ensemble] ─────► XGBoost + SVM (Spatial) + HMM (Temporal Sequence)
              │
              ├── Match > 85% ─────► Replenish Buffer (+2) + Gated Baseline Adaptation
              ├── Match 40%–85% ───► Hold Baseline (No Update) + Monitor Drift
              └── Match < 40% ─────► Deplete Buffer (-15) ──► Score <= 0 ──► Trigger enx.bat

### Repository Modules
1. **`1_data_collector.py`** — Low-level input hook listener capturing microsecond-resolution `KeyDown` and `KeyUp` telemetry locally into `user_data/<username>_raw.csv`.
2. **`2_model_builder.py`** — Feature engineering, IQR/MAD outlier sanitization, and hybrid ensemble training pipeline serializing XGBoost, SVM, and HMM into `models/<username>_brain.pkl`.
3. **`3_sentinel.py`** — Real-time background inference daemon evaluating 30–50 keystroke rolling windows and managing the stateful confidence decay buffer.
4. **`enx.bat`** — Modular local countermeasure script triggered upon sustained buffer depletion (customizable for OS workstation lock via `LockWorkStation`, session token revocation, or local SOC webhook alerts).

---

## Quickstart (Local Prototype Execution)

1. **Collect Baseline Telemetry:** Run `python 1_data_collector.py`, enter a username, type naturally for 2–5 minutes (200–300+ keystrokes), and press `ESC` to generate `user_data/<username>_raw.csv`.
2. **Train Hybrid Ensemble:** Run `python 2_model_builder.py` with the same username to sanitize timing vectors and serialize `models/<username>_brain.pkl`.
3. **Start Edge Sentinel:** Run `python 3_sentinel.py` to start real-time post-login session protection and automated `enx.bat` remediation.
