SAMPLE_CBC = """COMPLETE BLOOD COUNT
Date: 2024-11-15
WBC: 11.2 x10^3/uL (Ref: 4.5-11.0)
RBC: 4.8 x10^6/uL (Ref: 4.7-6.1)
Hemoglobin: 14.2 g/dL (Ref: 13.5-17.5)
Hematocrit: 42.1% (Ref: 38.3-48.6)
MCV: 87.7 fL (Ref: 80-100)
Platelets: 245 x10^3/uL (Ref: 150-400)
Neutrophils: 72% (Ref: 40-70)
Lymphocytes: 20% (Ref: 20-40)"""

SAMPLE_BMP = """BASIC METABOLIC PANEL
Date: 2024-11-15
Glucose: 108 mg/dL (Ref: 70-100) [HIGH]
BUN: 18 mg/dL (Ref: 7-20)
Creatinine: 1.1 mg/dL (Ref: 0.7-1.3)
Sodium: 141 mEq/L (Ref: 136-145)
Potassium: 4.2 mEq/L (Ref: 3.5-5.0)
Chloride: 102 mEq/L (Ref: 98-106)
CO2: 24 mEq/L (Ref: 23-29)
Calcium: 9.4 mg/dL (Ref: 8.5-10.5)"""

SAMPLE_LIPID = """LIPID PANEL
Date: 2024-11-15
Total Cholesterol: 232 mg/dL (Ref: <200) [HIGH]
LDL Cholesterol: 155 mg/dL (Ref: <100) [HIGH]
HDL Cholesterol: 42 mg/dL (Ref: >40)
Triglycerides: 178 mg/dL (Ref: <150) [HIGH]
VLDL: 35 mg/dL (Ref: 5-40)
Total Cholesterol/HDL Ratio: 5.5 (Ref: <5.0) [HIGH]"""

SAMPLE_XRAY = """CHEST X-RAY -- PA AND LATERAL
Clinical History: Cough x 2 weeks
Findings: The cardiomediastinal silhouette is within normal limits. \
Lungs are clear bilaterally without focal consolidation, effusion, or \
pneumothorax. No acute osseous abnormality. The visualized soft tissues \
are unremarkable.
Impression: No acute cardiopulmonary process. Normal chest radiograph."""

SAMPLES = {
    "Complete Blood Count (CBC)": SAMPLE_CBC,
    "Basic Metabolic Panel": SAMPLE_BMP,
    "Lipid Panel": SAMPLE_LIPID,
    "Chest X-Ray": SAMPLE_XRAY,
}
