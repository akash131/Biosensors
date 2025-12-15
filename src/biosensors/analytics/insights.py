"""Health insights generator for biosensor data."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class InsightSeverity(Enum):
    """Severity of health insights."""
    INFO = "info"
    SUGGESTION = "suggestion"
    WARNING = "warning"
    ACTION_REQUIRED = "action_required"


@dataclass
class HealthInsight:
    """A health insight derived from biosensor data."""
    id: str
    category: str  # glucose, cardiovascular, respiratory, activity
    title: str
    description: str
    severity: InsightSeverity
    reading_type: str
    metrics: dict[str, Any] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    acknowledged: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "severity": self.severity.value,
            "reading_type": self.reading_type,
            "metrics": self.metrics,
            "recommendations": self.recommendations,
            "created_at": self.created_at.isoformat(),
            "acknowledged": self.acknowledged,
        }


class InsightEngine:
    """
    Generates actionable health insights from biosensor analytics.

    Analyzes patterns, trends, and metrics to provide personalized
    health recommendations.
    """

    def __init__(self):
        self._insights: list[HealthInsight] = []

    @property
    def insights(self) -> list[HealthInsight]:
        """Get all generated insights."""
        return self._insights

    def clear(self) -> None:
        """Clear all insights."""
        self._insights.clear()

    def analyze_glucose(self, metrics: dict) -> list[HealthInsight]:
        """Generate insights from glucose metrics."""
        insights = []

        if not metrics:
            return insights

        # Time in range insight
        tir = metrics.get('time_in_range', 0)
        if tir < 70:
            severity = InsightSeverity.ACTION_REQUIRED if tir < 50 else InsightSeverity.WARNING
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="glucose",
                title="Time in Range Below Target",
                description=f"Your glucose is in range {tir:.1f}% of the time. "
                           f"The target is at least 70%.",
                severity=severity,
                reading_type="glucose",
                metrics={"time_in_range": tir, "target": 70},
                recommendations=[
                    "Review meal timing and carbohydrate intake",
                    "Consider discussing medication adjustments with your healthcare provider",
                    "Track meals and activities to identify patterns",
                ],
            ))

        # Low glucose insight
        time_low = metrics.get('time_below_range', 0)
        if time_low > 4:
            severity = InsightSeverity.ACTION_REQUIRED if time_low > 10 else InsightSeverity.WARNING
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="glucose",
                title="Frequent Low Glucose Episodes",
                description=f"You are experiencing low glucose {time_low:.1f}% of the time. "
                           f"Target is less than 4%.",
                severity=severity,
                reading_type="glucose",
                metrics={"time_below_range": time_low, "target": 4},
                recommendations=[
                    "Keep fast-acting glucose readily available",
                    "Review insulin dosing with your healthcare provider",
                    "Consider adjusting mealtime insulin before exercise",
                ],
            ))

        # High glucose insight
        time_high = metrics.get('time_above_range', 0)
        if time_high > 25:
            severity = InsightSeverity.WARNING if time_high < 50 else InsightSeverity.ACTION_REQUIRED
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="glucose",
                title="Elevated Glucose Levels",
                description=f"Your glucose is above range {time_high:.1f}% of the time. "
                           f"Target is less than 25%.",
                severity=severity,
                reading_type="glucose",
                metrics={"time_above_range": time_high, "target": 25},
                recommendations=[
                    "Review carbohydrate portions at meals",
                    "Increase physical activity if possible",
                    "Discuss medication optimization with your healthcare provider",
                ],
            ))

        # Variability insight
        cv = metrics.get('coefficient_of_variation', 0)
        if cv > 36:
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="glucose",
                title="High Glucose Variability",
                description=f"Your glucose variability (CV {cv:.1f}%) is above the target of 36%. "
                           f"High variability may increase risk of complications.",
                severity=InsightSeverity.SUGGESTION,
                reading_type="glucose",
                metrics={"coefficient_of_variation": cv, "target": 36},
                recommendations=[
                    "Maintain consistent meal timing",
                    "Balance carbohydrates with protein and healthy fats",
                    "Consider low-glycemic index foods",
                ],
            ))

        # GMI insight
        gmi = metrics.get('gmi', 0)
        if gmi >= 7:
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="glucose",
                title="Glucose Management Indicator",
                description=f"Your GMI of {gmi:.1f}% suggests an estimated A1C in this range. "
                           f"Target GMI for most people is below 7%.",
                severity=InsightSeverity.INFO,
                reading_type="glucose",
                metrics={"gmi": gmi, "target": 7},
                recommendations=[
                    "Discuss A1C targets with your healthcare provider",
                    "Consider overall diabetes management plan review",
                ],
            ))

        self._insights.extend(insights)
        return insights

    def analyze_cardiovascular(self, metrics: dict) -> list[HealthInsight]:
        """Generate insights from cardiovascular metrics."""
        insights = []

        if not metrics:
            return insights

        bp_data = metrics.get('blood_pressure', {})
        hr_data = metrics.get('heart_rate', {})
        hrv_data = metrics.get('hrv', {})

        # Blood pressure insights
        systolic = bp_data.get('systolic_mean', 0)
        diastolic = bp_data.get('diastolic_mean', 0)

        if systolic >= 130 or diastolic >= 80:
            severity = InsightSeverity.ACTION_REQUIRED if systolic >= 140 or diastolic >= 90 else InsightSeverity.WARNING
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="cardiovascular",
                title="Elevated Blood Pressure",
                description=f"Your average blood pressure is {systolic:.0f}/{diastolic:.0f} mmHg. "
                           f"This is considered elevated or high.",
                severity=severity,
                reading_type="blood_pressure",
                metrics={"systolic_mean": systolic, "diastolic_mean": diastolic},
                recommendations=[
                    "Reduce sodium intake",
                    "Maintain a healthy weight",
                    "Exercise regularly",
                    "Limit alcohol consumption",
                    "Manage stress",
                    "Discuss with your healthcare provider",
                ],
            ))
        elif systolic < 90 or diastolic < 60:
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="cardiovascular",
                title="Low Blood Pressure",
                description=f"Your average blood pressure is {systolic:.0f}/{diastolic:.0f} mmHg, "
                           f"which is below normal.",
                severity=InsightSeverity.SUGGESTION,
                reading_type="blood_pressure",
                metrics={"systolic_mean": systolic, "diastolic_mean": diastolic},
                recommendations=[
                    "Stay hydrated",
                    "Stand up slowly to prevent dizziness",
                    "Discuss with your healthcare provider if symptomatic",
                ],
            ))

        # Heart rate insights
        hr_mean = hr_data.get('mean', 0)
        resting_hr = hr_data.get('resting', 0)

        if resting_hr and resting_hr > 100:
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="cardiovascular",
                title="Elevated Resting Heart Rate",
                description=f"Your estimated resting heart rate is {resting_hr:.0f} bpm, "
                           f"which is above the normal range of 60-100 bpm.",
                severity=InsightSeverity.SUGGESTION,
                reading_type="ecg",
                metrics={"resting_heart_rate": resting_hr},
                recommendations=[
                    "Regular cardiovascular exercise can lower resting heart rate",
                    "Reduce caffeine intake",
                    "Practice relaxation techniques",
                    "Discuss with your healthcare provider if persistent",
                ],
            ))

        # HRV insights
        sdnn = hrv_data.get('sdnn')
        if sdnn and sdnn < 50:
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="cardiovascular",
                title="Reduced Heart Rate Variability",
                description=f"Your HRV (SDNN: {sdnn:.1f}ms) indicates reduced autonomic function. "
                           f"Higher HRV is generally associated with better health.",
                severity=InsightSeverity.INFO,
                reading_type="ecg",
                metrics={"hrv_sdnn": sdnn},
                recommendations=[
                    "Regular exercise can improve HRV",
                    "Practice deep breathing exercises",
                    "Ensure adequate sleep",
                    "Manage stress levels",
                ],
            ))

        self._insights.extend(insights)
        return insights

    def analyze_respiratory(self, metrics: dict) -> list[HealthInsight]:
        """Generate insights from respiratory metrics."""
        insights = []

        if not metrics:
            return insights

        spo2_data = metrics.get('oxygen_saturation', {})
        spiro_data = metrics.get('spirometry', {})

        # SpO2 insights
        spo2_mean = spo2_data.get('mean', 100)
        time_below_90 = spo2_data.get('time_below_90', 0)

        if spo2_mean < 94:
            severity = InsightSeverity.ACTION_REQUIRED if spo2_mean < 90 else InsightSeverity.WARNING
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="respiratory",
                title="Low Oxygen Saturation",
                description=f"Your average SpO2 is {spo2_mean:.1f}%. "
                           f"Normal values are typically 95-100%.",
                severity=severity,
                reading_type="oximeter",
                metrics={"spo2_mean": spo2_mean},
                recommendations=[
                    "Discuss with your healthcare provider promptly",
                    "Avoid smoking and secondhand smoke",
                    "Consider evaluation for sleep apnea if readings are low at night",
                ],
            ))

        if time_below_90 > 5:
            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="respiratory",
                title="Significant Desaturation Events",
                description=f"Your oxygen saturation drops below 90% "
                           f"{time_below_90:.1f}% of the time.",
                severity=InsightSeverity.ACTION_REQUIRED,
                reading_type="oximeter",
                metrics={"time_below_90": time_below_90},
                recommendations=[
                    "Seek evaluation for underlying respiratory conditions",
                    "Consider sleep study to evaluate for sleep apnea",
                    "Discuss supplemental oxygen needs with your healthcare provider",
                ],
            ))

        # Spirometry insights
        fev1_pct = spiro_data.get('fev1_percent_predicted')
        pattern = spiro_data.get('pattern')

        if pattern == 'obstructive' and fev1_pct:
            severity_map = {
                'mild': InsightSeverity.INFO,
                'moderate': InsightSeverity.SUGGESTION,
                'severe': InsightSeverity.WARNING,
                'very_severe': InsightSeverity.ACTION_REQUIRED,
            }

            if fev1_pct >= 80:
                obstruction = 'mild'
            elif fev1_pct >= 50:
                obstruction = 'moderate'
            elif fev1_pct >= 30:
                obstruction = 'severe'
            else:
                obstruction = 'very_severe'

            insights.append(HealthInsight(
                id=str(uuid.uuid4()),
                category="respiratory",
                title=f"{obstruction.replace('_', ' ').title()} Airway Obstruction",
                description=f"Your spirometry shows an obstructive pattern with "
                           f"FEV1 at {fev1_pct:.1f}% of predicted.",
                severity=severity_map.get(obstruction, InsightSeverity.INFO),
                reading_type="spirometer",
                metrics={"fev1_percent_predicted": fev1_pct, "pattern": pattern},
                recommendations=[
                    "Follow your prescribed inhaler regimen",
                    "Avoid respiratory irritants and triggers",
                    "Get annual flu vaccination",
                    "Discuss pulmonary rehabilitation if applicable",
                ],
            ))

        self._insights.extend(insights)
        return insights

    def get_summary(self) -> dict:
        """Get summary of all insights."""
        by_severity = {}
        for insight in self._insights:
            sev = insight.severity.value
            if sev not in by_severity:
                by_severity[sev] = 0
            by_severity[sev] += 1

        by_category = {}
        for insight in self._insights:
            cat = insight.category
            if cat not in by_category:
                by_category[cat] = 0
            by_category[cat] += 1

        return {
            "total_insights": len(self._insights),
            "by_severity": by_severity,
            "by_category": by_category,
            "action_required": by_severity.get('action_required', 0),
            "unacknowledged": sum(1 for i in self._insights if not i.acknowledged),
        }
