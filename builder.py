import pandas as pd
import numpy as np
import joblib
import xgboost as xgb
import os
from sklearn.linear_model import SGDClassifier
from sklearn.preprocessing import RobustScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix
from hmmlearn import hmm

DATA_FOLDER = "user_data"
MODEL_FOLDER = "models"
if not os.path.exists(MODEL_FOLDER):
    os.makedirs(MODEL_FOLDER)

def build_model():
    print("=======================================")
    print(" Sapien AutheiX: CLEAN EVALUATION BUILDER ")
    print("=======================================")
    username = input("Enter Username to Build Model For (e.g., lacy): ").strip()
    raw_path = os.path.join(DATA_FOLDER, f"{username}_raw.csv")
    model_path = os.path.join(MODEL_FOLDER, f"{username}_brain.pkl")

    if not os.path.exists(raw_path):
        print(f"[!] Error: No data found for {username}.")
        return

    # 1. LOAD YOUR REAL DATA (The 4,809 rows of "YES")
    df = pd.read_csv(raw_path)
    df['dwell'] = df['release_timestamp'] - df['press_timestamp']
    df['flight'] = df['press_timestamp'] - df['release_timestamp'].shift(1)
    df['p2p'] = df['press_timestamp'].diff()
    df['r2r'] = df['release_timestamp'].diff()
    df = df.dropna()
    
    df = df[(df['dwell'] > 10) & (df['dwell'] < 1000)]
    X_owner = df[['dwell', 'flight', 'p2p', 'r2r']].values
    
    print(f"[+] Loaded {len(X_owner)} real keystrokes for {username}.")

    # 2. CREATE THE "HACKER" DATA (The "NO")
    # We must generate fake data so the AI has something to reject.
    hacker_dwell = np.random.uniform(50, 300, len(X_owner))
    hacker_flight = np.random.uniform(0, 400, len(X_owner))
    hacker_p2p = hacker_dwell + hacker_flight + np.random.normal(0, 5, len(X_owner))
    hacker_r2r = hacker_p2p + np.random.normal(0, 5, len(X_owner))
    X_intruder = np.column_stack([hacker_dwell, hacker_flight, hacker_p2p, hacker_r2r])

    # Combine Owner and Hacker into one big dataset
    X_total = np.vstack([X_owner, X_intruder])
    y_total = np.hstack([np.ones(len(X_owner)), np.zeros(len(X_intruder))])

    # 3. THE 70:30 SPLIT
    # 70% goes to training, 30% is hidden for the final test
    X_train, X_test, y_train, y_test = train_test_split(X_total, y_total, test_size=0.3, random_state=42)

    # 4. TRAINING THE AI (on 70%)
    scaler = RobustScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # XGBoost
    dtrain = xgb.DMatrix(X_train_scaled, label=y_train)
    params = {'objective': 'binary:logistic', 'max_depth': 6, 'eval_metric': 'logloss'}
    xgb_model = xgb.train(params, dtrain, num_boost_round=100)

    # SVM
    svm_model = SGDClassifier(loss='log_loss')
    svm_model.fit(X_train_scaled, y_train)

    # HMM
    X_owner_train = X_train_scaled[y_train == 1]
    hmm_model = hmm.GaussianHMM(n_components=2, n_iter=100)
    hmm_model.fit(X_owner_train)

    # 5. TESTING THE AI (on 30%)
    print("\n--- GENERATING IEEE TABLE III METRICS ---")
    dtest = xgb.DMatrix(X_test_scaled)
    s_xgb = xgb_model.predict(dtest)
    s_svm = svm_model.predict_proba(X_test_scaled)[:, 1]
    
    s_hmm_raw = np.array([hmm_model.score(x.reshape(1, -1)) for x in X_test_scaled])
    if s_hmm_raw.max() == s_hmm_raw.min():
        s_hmm = np.zeros_like(s_hmm_raw)
    else:
        s_hmm = (s_hmm_raw - s_hmm_raw.min()) / (s_hmm_raw.max() - s_hmm_raw.min())

    # Calculate final score
    ensemble_score = (0.5 * s_xgb) + (0.3 * s_svm) + (0.2 * s_hmm)
    y_pred = (ensemble_score > 0.5).astype(int)

    tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
    
    accuracy = (tp + tn) / (tp + tn + fp + fn) * 100
    far = (fp / (fp + tn)) * 100
    frr = (fn / (fn + tp)) * 100

    print(f"RESULT: Accuracy: {accuracy:.2f}% | FAR: {far:.2f}% | FRR: {frr:.2f}%")
    print("------------------------------------------\n")

    # 6. SAVE
    brain = {
        'scaler': scaler, 'xgb': xgb_model, 'svm': svm_model, 'hmm': hmm_model,
        'weights': {'alpha': 0.5, 'beta': 0.3, 'gamma': 0.2}, 'user': username
    }
    joblib.dump(brain, model_path)

if __name__ == "__main__":
    build_model()
