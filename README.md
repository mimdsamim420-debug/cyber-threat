# 🛡️ PWNDORA TechScreen

> **AI-Powered Dynamic Cybersecurity Technical Screening & Skill-Gap Remediation Platform**

PWNDORA TechScreen is an enterprise-grade cyber talent assessment platform built for technical recruiters and SOC/DFIR leads. It automatically converts raw Job Descriptions (JDs) into role-tailored cybersecurity assessments, enforces real-time proctoring integrity, and maps identified skill gaps directly to **PWNDORA Remediation Labs**.

---

## 🎯 Problem Statement
1. **Generic Technical Screening:** Standard hiring assessments use static multiple-choice questions that fail to evaluate real-world SOC/DFIR incident response reasoning.
2. **Integrity & Cheating Risks:** Remote technical evaluations lack lightweight, non-intrusive proctoring to detect tab switching or AI copy-pasting.
3. **No Remediation Guidance:** Candidate rejections or skill shortfalls rarely come with actionable learning pathways.

---

## 🚀 Key Features

* **⚡ JD-Aligned Dynamic Test Generation:** Paste any Job Description (e.g., *SOC Analyst L2*, *DFIR Specialist*, *Web App Pentester*), and the engine dynamically constructs scenario-based questions mapped to required technical domains.
* **🛡️ Real-Time Proctored Integrity Engine:** 
  * Tracks window focus loss & browser tab switching in real-time.
  * Logs suspicious text copy-paste events.
  * Generates an overall candidate **Integrity Score (%)**.
* **📝 Question-by-Question AI Evaluation:** Detailed rubric scoring with transparent feedback explaining why marks were awarded or deducted.
* **🚀 PWNDORA Lab Remediation Mapping:** Automatically identifies technical domain gaps and maps candidates directly to interactive **PWNDORA Remediation Labs** to bridge their knowledge shortfalls.

---

## 🛠️ Tech Stack

* **Frontend:** React.js, Vite, Tailwind CSS, Lucide Icons, React Router v6
* **Backend:** Python, FastAPI, Uvicorn, REST API Architecture
* **State & Proctoring:** Custom React Hooks for Browser Visibility API & Clipboard Events

---

## 📂 Project Architecture
