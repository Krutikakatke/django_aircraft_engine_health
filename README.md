✈️ AI Aircraft Engine Health Monitoring System

🚀 An AI-powered predictive maintenance platform for aircraft engines that analyzes engine parameters and predicts health status, failure risk, and maintenance needs.

⸻

🔥 Overview

This project uses Machine Learning + Django to monitor aircraft engine performance and predict failures before they occur.

It helps:
	•	Reduce unexpected breakdowns
	•	Improve safety
	•	Optimize maintenance schedules
	•	Lower operational costs

⸻

🧠 Features

✔ Predict engine health using ML model
✔ Upload and analyze engine data
✔ Real-time prediction results
✔ Scaler + trained model integration
✔ Clean Django backend structure
✔ Ready for dashboard integration

⸻

🛠️ Tech Stack

Backend:
	•	Python
	•	Django

Machine Learning:
	•	Scikit-learn
	•	NumPy / Pandas

Model Files:
	•	turbofan_model.h5
	•	scaler.pkl

⸻

📁 Project Structure
aero_core/
│── settings.py
│── urls.py

core/           # Main app logic  
predictor/      # ML prediction module  

manage.py  
requirements.txt  
scaler.pkl  
turbofan_model.h5  

⚙️ Installation

1. Clone the repository
2. Create virtual environment
3. Install dependencies
4. Run migrations
5. Start server

📊 How It Works
	1.	Input engine parameters (temperature, pressure, cycles, etc.)
	2.	Data is preprocessed using scaler.pkl
	3.	ML model (turbofan_model.h5) predicts engine condition
	4.	Output shows:
	•	Health status
	•	Failure risk
	•	Maintenance suggestion

⸻

🎯 Future Enhancements
	•	Real-time IoT sensor integration
	•	Advanced dashboard (React + Charts)
	•	Alert system for critical failures
	•	Deployment on cloud (AWS/GCP)
	•	Explainable AI insights

⸻

💼 Why This Project Matters

This project demonstrates:
	•	Real-world AI application
	•	Full-stack development (ML + Backend)
	•	Industry use-case (Aviation Predictive Maintenance)
	•	Scalable system design

⸻

👩‍💻 Author

Krutika Katke
Aspiring AI Engineer | Building real-world AI systems 🚀

⸻

⭐ Show Your Support

If you like this project, give it a ⭐ on GitHub!
