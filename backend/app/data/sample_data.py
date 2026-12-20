from __future__ import annotations

import io
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

SYNTHETIC_PATIENT_RECORDS: List[Dict[str, Any]] = [
    {"patient_id": "SYN-001", "name": "Aarav Sharma", "date_of_birth": "1981-04-12", "age": 45, "gender": "Male", "zip_code": "10001", "address": "12 Oak St", "phone": "555-0101", "email": "aarav.sharma@example.invalid", "diagnosis": "Type 2 Diabetes", "bmi": 29.4, "condition": "Chronic"},
    {"patient_id": "SYN-002", "name": "Elena Rostova", "date_of_birth": "1981-09-23", "age": 45, "gender": "Female", "zip_code": "10002", "address": "44 Pine Ave", "phone": "555-0102", "email": "elena.rostova@example.invalid", "diagnosis": "Hypertension", "bmi": 26.8, "condition": "Moderate"},
    {"patient_id": "SYN-003", "name": "Marcus Vance", "date_of_birth": "1964-11-05", "age": 62, "gender": "Male", "zip_code": "10003", "address": "78 Maple Rd", "phone": "555-0103", "email": "marcus.vance@example.invalid", "diagnosis": "Coronary Artery Disease", "bmi": 31.2, "condition": "Severe"},
    {"patient_id": "SYN-004", "name": "Priya Nair", "date_of_birth": "1994-02-17", "age": 32, "gender": "Female", "zip_code": "10001", "address": "19 Cedar Ln", "phone": "555-0104", "email": "priya.nair@example.invalid", "diagnosis": "Asthma", "bmi": 22.5, "condition": "Mild"},
    {"patient_id": "SYN-005", "name": "Liam O'Connor", "date_of_birth": "1975-07-30", "age": 51, "gender": "Male", "zip_code": "10004", "address": "90 Birch Blvd", "phone": "555-0105", "email": "liam.oconnor@example.invalid", "diagnosis": "Hypertension", "bmi": 28.1, "condition": "Moderate"},
    {"patient_id": "SYN-006", "name": "Sofia Alvarez", "date_of_birth": "1975-12-11", "age": 51, "gender": "Female", "zip_code": "10005", "address": "5 Elm Court", "phone": "555-0106", "email": "sofia.alvarez@example.invalid", "diagnosis": "Type 2 Diabetes", "bmi": 30.5, "condition": "Chronic"},
    {"patient_id": "SYN-007", "name": "Noah Takahashi", "date_of_birth": "1989-06-19", "age": 37, "gender": "Male", "zip_code": "20001", "address": "210 Spruce Way", "phone": "555-0107", "email": "noah.takahashi@example.invalid", "diagnosis": "Migraine", "bmi": 24.0, "condition": "Mild"},
    {"patient_id": "SYN-008", "name": "Chloe Dubois", "date_of_birth": "1958-03-08", "age": 68, "gender": "Female", "zip_code": "20002", "address": "33 Walnut St", "phone": "555-0108", "email": "chloe.dubois@example.invalid", "diagnosis": "Osteoarthritis", "bmi": 27.6, "condition": "Moderate"},
    {"patient_id": "SYN-009", "name": "Daniel Kim", "date_of_birth": "1983-08-14", "age": 43, "gender": "Male", "zip_code": "20003", "address": "67 Chestnut Dr", "phone": "555-0109", "email": "daniel.kim@example.invalid", "diagnosis": "Hyperlipidemia", "bmi": 27.9, "condition": "Mild"},
    {"patient_id": "SYN-010", "name": "Amara Okafor", "date_of_birth": "1991-01-25", "age": 35, "gender": "Female", "zip_code": "20001", "address": "104 Willow Pl", "phone": "555-0110", "email": "amara.okafor@example.invalid", "diagnosis": "Asthma", "bmi": 23.1, "condition": "Moderate"},
    {"patient_id": "SYN-011", "name": "Henrik Lindqvist", "date_of_birth": "1969-10-03", "age": 57, "gender": "Male", "zip_code": "30301", "address": "81 Poplar Ave", "phone": "555-0111", "email": "henrik.lindqvist@example.invalid", "diagnosis": "Type 2 Diabetes", "bmi": 32.4, "condition": "Severe"},
    {"patient_id": "SYN-012", "name": "Fatima Al-Mansoor", "date_of_birth": "1996-05-21", "age": 30, "gender": "Female", "zip_code": "30302", "address": "15 Ash St", "phone": "555-0112", "email": "fatima.almansoor@example.invalid", "diagnosis": "Iron Deficiency Anemia", "bmi": 20.8, "condition": "Mild"},
    {"patient_id": "SYN-013", "name": "Mateo Silva", "date_of_birth": "1978-11-29", "age": 48, "gender": "Male", "zip_code": "30303", "address": "52 Sycamore Rd", "phone": "555-0113", "email": "mateo.silva@example.invalid", "diagnosis": "Hypertension", "bmi": 29.0, "condition": "Moderate"},
    {"patient_id": "SYN-014", "name": "Hannah Weber", "date_of_birth": "1962-02-04", "age": 64, "gender": "Female", "zip_code": "30301", "address": "9 Magnolia Ln", "phone": "555-0114", "email": "hannah.weber@example.invalid", "diagnosis": "Coronary Artery Disease", "bmi": 28.7, "condition": "Severe"},
    {"patient_id": "SYN-015", "name": "Lucas Moreau", "date_of_birth": "1986-07-16", "age": 40, "gender": "Male", "zip_code": "10002", "address": "140 Cypress Blvd", "phone": "555-0115", "email": "lucas.moreau@example.invalid", "diagnosis": "Gastroesophageal Reflux", "bmi": 25.6, "condition": "Mild"},
    {"patient_id": "SYN-016", "name": "Zara Patel", "date_of_birth": "1993-09-09", "age": 33, "gender": "Female", "zip_code": "10004", "address": "222 Redwood Ct", "phone": "555-0116", "email": "zara.patel@example.invalid", "diagnosis": "Migraine", "bmi": 21.9, "condition": "Moderate"},
    {"patient_id": "SYN-017", "name": "Owen Gallagher", "date_of_birth": "1955-12-27", "age": 71, "gender": "Male", "zip_code": "20004", "address": "11 Hickory St", "phone": "555-0117", "email": "owen.gallagher@example.invalid", "diagnosis": "COPD", "bmi": 26.2, "condition": "Severe"},
    {"patient_id": "SYN-018", "name": "Mei-Ling Chen", "date_of_birth": "1972-04-06", "age": 54, "gender": "Female", "zip_code": "20002", "address": "73 Laurel Ave", "phone": "555-0118", "email": "meiling.chen@example.invalid", "diagnosis": "Hypothyroidism", "bmi": 24.8, "condition": "Chronic"},
    {"patient_id": "SYN-019", "name": "Tariq Hassan", "date_of_birth": "1980-01-13", "age": 46, "gender": "Male", "zip_code": "30304", "address": "38 Juniper Dr", "phone": "555-0119", "email": "tariq.hassan@example.invalid", "diagnosis": "Hyperlipidemia", "bmi": 28.3, "condition": "Moderate"},
    {"patient_id": "SYN-020", "name": "Isabella Rossi", "date_of_birth": "1967-06-28", "age": 59, "gender": "Female", "zip_code": "30302", "address": "61 Beechwood Way", "phone": "555-0120", "email": "isabella.rossi@example.invalid", "diagnosis": "Osteoarthritis", "bmi": 30.1, "condition": "Chronic"},
]

SYNTHETIC_CLINICAL_CASES: List[Dict[str, str]] = [
    {
        "case_id": "SYN-CASE-01",
        "title": "Acute Febrile Respiratory Presentation (Synthetic)",
        "text": "42-year-old male presents with acute fever, persistent cough, and moderate shortness of breath for 3 days. Patient denies chest pain or hemoptysis. Chest X-ray ordered; prescribed azithromycin and acetaminophen. Symptoms improved after 48 hours.",
    },
    {
        "case_id": "SYN-CASE-02",
        "title": "Migraine Evaluation (Synthetic)",
        "text": "29-year-old female reports severe throbbing headache and nausea since yesterday morning. No fever, no neck stiffness, and denies vision loss. Diagnosed with acute migraine; treated with sumatriptan and rest. Discharged in stable condition.",
    },
    {
        "case_id": "SYN-CASE-03",
        "title": "Type 2 Diabetes Follow-up (Synthetic)",
        "text": "56-year-old male with chronic type 2 diabetes and hypertension presents for routine review. Reports mild fatigue and occasional dizziness. Denies chest pain or blurred vision. Continuing metformin and lisinopril; HbA1c blood test ordered.",
    },
    {
        "case_id": "SYN-CASE-04",
        "title": "Suspected Pneumonia Workup (Synthetic)",
        "text": "67-year-old female admitted with severe dyspnea, productive cough, and high fever. Possible bacterial pneumonia suspected. No known drug allergies; denies abdominal pain. Initiated amoxicillin and oxygen therapy; echocardiogram performed.",
    },
    {
        "case_id": "SYN-CASE-05",
        "title": "Osteoarthritis Knee Pain (Synthetic)",
        "text": "61-year-old female complains of chronic right knee pain and mild joint swelling worsened by stairs. Denies fever or recent trauma. X-ray of the knee shows joint space narrowing consistent with osteoarthritis. Prescribed ibuprofen and physical therapy.",
    },
    {
        "case_id": "SYN-CASE-06",
        "title": "Acute Appendicitis Rule-Out (Synthetic)",
        "text": "24-year-old male presents with acute right lower quadrant abdominal pain, nausea, and low-grade fever. Denies diarrhea or urinary symptoms. Possible appendicitis noted; abdominal ultrasound and CT scan performed. Referred for surgical evaluation.",
    },
    {
        "case_id": "SYN-CASE-07",
        "title": "Asthma Exacerbation (Synthetic)",
        "text": "19-year-old female with history of asthma presents with moderate wheezing and cough after exercise. Denies fever or chest pain. Administered albuterol nebulizer and prednisone. Wheezing resolved prior to discharge.",
    },
    {
        "case_id": "SYN-CASE-08",
        "title": "Hypertensive Urgency Assessment (Synthetic)",
        "text": "58-year-old male reports mild headache and palpitations. Blood pressure elevated; denies chest pain, shortness of breath, or neurological deficits. ECG normal. Adjusted amlodipine dosage and scheduled outpatient follow-up.",
    },
    {
        "case_id": "SYN-CASE-09",
        "title": "Gastroesophageal Reflux Review (Synthetic)",
        "text": "45-year-old female complains of chronic heartburn and mild epigastric discomfort after meals. Denies dysphagia, vomiting, or weight loss. Started omeprazole daily with dietary counseling. Follow-up in 4 weeks.",
    },
    {
        "case_id": "SYN-CASE-10",
        "title": "Dermatologic Lesion Screening (Synthetic)",
        "text": "52-year-old male presents for evaluation of an asymmetric pigmented skin lesion on the left shoulder. Patient denies pain, itching, or bleeding. Dermoscopy performed and biopsy scheduled to rule out melanoma.",
    },
]


def generate_synthetic_medical_images() -> List[Tuple[str, str, bytes]]:
    """
    Generate a small set of synthetic, clearly labelled test images (PNG bytes)
    for immediate demonstration of Module 3 without downloading external datasets.
    Includes one intentional near-duplicate to demonstrate perceptual hash detection.
    Returns list of (filename, label, png_bytes).
    """
    specs = [
        ("syn_chest_xray_01.png", "Chest_Radiograph", "xray", 11, False),
        ("syn_chest_xray_02.png", "Chest_Radiograph", "xray", 22, False),
        ("syn_chest_xray_01_dup.png", "Chest_Radiograph", "xray", 11, True),  # near duplicate of 01
        ("syn_brain_mri_01.png", "Brain_MRI", "mri", 33, False),
        ("syn_brain_mri_02.png", "Brain_MRI", "mri", 44, False),
        ("syn_skin_lesion_01.png", "Skin_Lesion", "skin", 55, False),
        ("syn_skin_lesion_02.png", "Skin_Lesion", "skin", 66, False),
    ]

    results: List[Tuple[str, str, bytes]] = []
    for filename, label, kind, seed, is_near_dup in specs:
        rng = np.random.default_rng(seed)
        size = (256, 256)
        if kind == "xray":
            base = np.zeros((256, 256, 3), dtype=np.uint8)
            # Dark background with lighter central thoracic-like ellipse
            yy, xx = np.mgrid[:256, :256]
            dist = ((xx - 128) / 70.0) ** 2 + ((yy - 128) / 90.0) ** 2
            intensity = np.clip(180 * np.exp(-dist * 0.9) + rng.normal(0, 8, (256, 256)), 10, 235).astype(np.uint8)
            base[:, :, 0] = intensity
            base[:, :, 1] = intensity
            base[:, :, 2] = np.clip(intensity + 6, 0, 255)
        elif kind == "mri":
            base = np.zeros((256, 256, 3), dtype=np.uint8)
            yy, xx = np.mgrid[:256, :256]
            ring = np.exp(-(((xx - 128) ** 2 + (yy - 128) ** 2 - 4200) ** 2) / 9e6)
            core = np.exp(-((xx - 128) ** 2 + (yy - 128) ** 2) / 2800.0)
            intensity = np.clip(190 * ring + 110 * core + rng.normal(0, 6, (256, 256)), 5, 245).astype(np.uint8)
            base[:, :, 0] = intensity
            base[:, :, 1] = intensity
            base[:, :, 2] = intensity
        else:
            # Skin-like warm tone with a central pigmented region
            base = np.full((256, 256, 3), [215, 175, 150], dtype=np.uint8)
            yy, xx = np.mgrid[:256, :256]
            spot = ((xx - 130) / 36.0) ** 2 + ((yy - 124) / 30.0) ** 2 < 1.0
            base[spot] = [110, 68, 52]
            noise = rng.integers(-6, 7, (256, 256, 3))
            base = np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        img = Image.fromarray(base, mode="RGB")
        draw = ImageDraw.Draw(img)
        if is_near_dup:
            # Slight brightness/crop-like border change to simulate near-duplicate
            draw.rectangle([0, 0, 255, 255], outline=(40, 40, 40), width=3)
        draw.text((8, 236), "SYNTHETIC DEMO", fill=(160, 220, 200))

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        results.append((filename, label, buf.getvalue()))

    return results
