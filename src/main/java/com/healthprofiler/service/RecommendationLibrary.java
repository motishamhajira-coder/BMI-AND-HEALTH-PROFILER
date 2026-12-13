package com.healthprofiler.service;

import com.healthprofiler.enums.BMICategory;
import com.healthprofiler.enums.HealthCondition;
import com.healthprofiler.enums.RecommendationPriority;
import com.healthprofiler.model.Recommendation;
import org.springframework.stereotype.Component;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

import static com.healthprofiler.enums.RecommendationCategory.BMI_GUIDANCE;
import static com.healthprofiler.enums.RecommendationCategory.DIETARY_RESTRICTIONS;
import static com.healthprofiler.enums.RecommendationCategory.HEALTHY_AGEING;
import static com.healthprofiler.enums.RecommendationCategory.HYDRATION;
import static com.healthprofiler.enums.RecommendationCategory.MEDICAL_SAFETY;
import static com.healthprofiler.enums.RecommendationCategory.NUTRITION;
import static com.healthprofiler.enums.RecommendationCategory.PHYSICAL_ACTIVITY;
import static com.healthprofiler.enums.RecommendationCategory.RECOVERY;
import static com.healthprofiler.enums.RecommendationCategory.SLEEP;
import static com.healthprofiler.enums.RecommendationPriority.CONTEXTUAL;
import static com.healthprofiler.enums.RecommendationPriority.DIRECT;
import static com.healthprofiler.enums.RecommendationPriority.GENERAL;

@Component
public class RecommendationLibrary {

    private final Map<String, Recommendation> recommendations;

    public RecommendationLibrary() {
        this.recommendations = Collections.unmodifiableMap(build());
    }

    public Recommendation get(String id) {
        return recommendations.get(id);
    }

    public Map<String, Recommendation> all() {
        return recommendations;
    }

    private Map<String, Recommendation> build() {
        Map<String, Recommendation> map = new LinkedHashMap<>();

        add(map, Recommendation.builder(RecommendationIds.MS_DIABETES, MEDICAL_SAFETY,
                "If you have diabetes, discuss changes to meals, activity, and timing with your care team, especially if you take insulin or other glucose-lowering medication.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.DIABETES)
                .rule("Health condition contains DIABETES.")
                .source("General diabetes self-management guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_HIGH_BLOOD_PRESSURE, MEDICAL_SAFETY,
                "If you have high blood pressure, ask your clinician before making major changes to activity intensity or diet, and keep taking prescribed medication as directed.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.HIGH_BLOOD_PRESSURE)
                .rule("Health condition contains HIGH_BLOOD_PRESSURE.")
                .source("General blood-pressure guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_HEART_DISEASE, MEDICAL_SAFETY,
                "If you have heart disease, follow your clinician's plan for activity intensity, and stop and seek help for chest pain, dizziness, or unusual breathlessness.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.HEART_DISEASE)
                .rule("Health condition contains HEART_DISEASE.")
                .source("General cardiovascular safety guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_THYROID, MEDICAL_SAFETY,
                "If you have a thyroid disorder, discuss significant changes to weight, diet, or activity with your care team so treatment and monitoring stay aligned.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.THYROID_DISORDERS)
                .rule("Health condition contains THYROID_DISORDERS.")
                .source("General thyroid care guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_ASTHMA, MEDICAL_SAFETY,
                "If you have asthma, follow your prescribed action plan and warm up gradually; keep reliever medication available during activity.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.ASTHMA)
                .rule("Health condition contains ASTHMA.")
                .source("General asthma action-plan guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_PCOS, MEDICAL_SAFETY,
                "If you have PCOS, seek individualised clinical guidance for nutrition, activity, and treatment decisions.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.PCOS)
                .rule("Health condition contains PCOS.")
                .source("General PCOS guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_OTHER_CONDITION, MEDICAL_SAFETY,
                "For the other health condition you reported, ask a qualified healthcare professional about precautions before major diet or activity changes.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.OTHER)
                .rule("Health condition contains OTHER and free text may be present.")
                .source("General clinical safety guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_FLUID_RESTRICTION, MEDICAL_SAFETY,
                "Because you reported a condition that may affect fluid balance, do not increase fluid intake unless your care team advises it.")
                .priority(RecommendationPriority.MEDICAL_SAFETY).conditions(HealthCondition.HEART_DISEASE)
                .rule("HEART_DISEASE selected or free text mentions kidney, renal, dialysis, fluid restriction, heart failure, liver, or cirrhosis.")
                .source("General fluid-balance safety guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.MS_KIDNEY, MEDICAL_SAFETY,
                "You mentioned a kidney-related concern; ask your care team about safe fluid, protein, and electrolyte intake before changing your diet.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Other health condition free text mentions kidney, renal, or dialysis.")
                .source("General kidney care guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_NUTS, DIETARY_RESTRICTIONS,
                "Avoid foods containing nuts and check labels for 'may contain' or cross-contact warnings.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains NUTS.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_MILK, DIETARY_RESTRICTIONS,
                "Avoid milk and milk-containing foods, and check labels for whey, casein, and cross-contact warnings.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains MILK.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_EGGS, DIETARY_RESTRICTIONS,
                "Avoid egg and egg-containing foods, and check labels for albumin, egg lecithin, and cross-contact warnings.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains EGGS.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_SOY, DIETARY_RESTRICTIONS,
                "Avoid soy and soy-containing ingredients such as tofu, edamame, and some protein isolates, and check labels.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains SOY.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_SEAFOOD, DIETARY_RESTRICTIONS,
                "Avoid the seafood you are allergic to and check labels and kitchen cross-contact, especially for fish sauce and shellfish stock.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains SEAFOOD.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_WHEAT, DIETARY_RESTRICTIONS,
                "Avoid wheat and wheat-containing foods, and check labels for hidden sources and cross-contact.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains WHEAT.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_ALLERGY_OTHER, DIETARY_RESTRICTIONS,
                "Avoid the food allergen you specified and check ingredient labels and cross-contact warnings.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("Food allergy contains OTHER.")
                .source("General allergen avoidance guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.DS_RESTRICTION_FOLLOW, DIETARY_RESTRICTIONS,
                "Continue following your reported dietary restriction(s); check labels and make sure the pattern still provides enough protein, fibre, vitamins, and minerals.")
                .priority(DIRECT)
                .rule("One or more dietary restrictions are selected.")
                .source("General dietary-pattern guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.BMI_UNDERWEIGHT, BMI_GUIDANCE,
                "Your BMI is below the adult healthy range. Focus on regular, nutrient-dense meals and gradual weight gain; consider a dietitian or clinician for personalised support.")
                .priority(DIRECT).bmi(BMICategory.UNDERWEIGHT)
                .rule("Age is at least 20 and BMI category is UNDERWEIGHT.")
                .source("WHO adult BMI screening categories")
                .build());

        add(map, Recommendation.builder(RecommendationIds.BMI_HEALTHY, BMI_GUIDANCE,
                "Your BMI is within the adult healthy range. Keep balanced meals, regular movement, sleep, and routine check-ups part of your routine.")
                .priority(DIRECT).bmi(BMICategory.NORMAL_WEIGHT)
                .rule("Age is at least 20 and BMI category is NORMAL_WEIGHT.")
                .source("WHO adult BMI screening categories")
                .build());

        add(map, Recommendation.builder(RecommendationIds.BMI_OVERWEIGHT, BMI_GUIDANCE,
                "Your BMI is above the adult healthy range. Small, sustainable changes to portions, movement, and sleep can support gradual improvement.")
                .priority(DIRECT).bmi(BMICategory.OVERWEIGHT)
                .rule("Age is at least 20 and BMI category is OVERWEIGHT.")
                .source("WHO adult BMI screening categories")
                .build());

        add(map, Recommendation.builder(RecommendationIds.BMI_OBESE, BMI_GUIDANCE,
                "Your BMI is in the obesity range. Consider working with a healthcare professional on a safe, personalised plan, and start activity gently.")
                .priority(DIRECT).bmi(BMICategory.OBESE)
                .rule("Age is at least 20 and BMI category is OBESE.")
                .source("WHO adult BMI screening categories")
                .build());

        add(map, Recommendation.builder(RecommendationIds.BMI_AGE_GATE, BMI_GUIDANCE,
                "Adult BMI categories are not applied for people under 20. Growth and development need a different assessment; ask a paediatric professional if you have concerns.")
                .priority(DIRECT)
                .rule("Age is below 20.")
                .source("WHO BMI guidance for children and adolescents")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_BALANCED, NUTRITION,
                "Build meals around vegetables, fruit, whole grains, and a protein source; choose minimally processed foods most often.")
                .priority(GENERAL).restrictions("GLUTEN")
                .rule("No gluten-free restriction or wheat allergy is present.")
                .source("General balanced-eating guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_BALANCED_GLUTEN_FREE, NUTRITION,
                "Build meals around vegetables, fruit, gluten-free grains such as rice, quinoa, or maize, and a suitable protein source.")
                .priority(GENERAL)
                .rule("GLUTEN_FREE is selected or WHEAT allergy is reported.")
                .source("General gluten-free eating guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_LOW_INTAKE, NUTRITION,
                "Your reported intake is on the lower side. Prioritise regular, nutrient-dense meals and avoid skipping meals; if the low intake is unintentional, speak with a clinician.")
                .priority(DIRECT)
                .rule("Calorie intake category is UNDER_1200 or C1200_1800.")
                .source("General energy-intake guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_HIGH_INTAKE, NUTRITION,
                "Your reported intake is on the higher side. Focus on balanced portions and minimally processed foods rather than abrupt restriction.")
                .priority(DIRECT)
                .rule("Calorie intake category is C2400_3000 or OVER_3000.")
                .source("General energy-intake guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_INTAKE_UNSURE, NUTRITION,
                "You were unsure about daily calorie intake. A brief food log can raise awareness; calorie numbers are a guide, not a diagnosis.")
                .priority(DIRECT)
                .rule("Calorie intake category is NOT_SURE or absent.")
                .source("General nutrition-awareness guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_PROTEIN_OMNI, NUTRITION,
                "Include a protein source at meals, such as eggs, fish, poultry, lentils, beans, or tofu according to your preferences.")
                .priority(GENERAL).restrictions("EGGS", "SEAFOOD")
                .rule("No vegetarian, vegan, eggetarian, egg-allergy, or seafood-allergy constraint is present.")
                .source("General protein guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.NUT_PROTEIN_PLANT, NUTRITION,
                "Include plant proteins such as lentils, beans, chickpeas, or split peas; add tofu or tempeh if soy is suitable for you.")
                .priority(DIRECT)
                .rule("Vegetarian, vegan, eggetarian, egg allergy, or seafood allergy is present.")
                .source("General plant-protein guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.HYDRATION_BELOW_BASELINE, HYDRATION,
                "Your reported water intake may sit below the general 2-litre screening baseline. Keep water available and sip regularly through the day; needs rise with heat and activity.")
                .priority(DIRECT)
                .rule("No fluid-restriction concern and water intake is LESS_THAN_1_LITRE or ONE_TO_TWO_LITRES.")
                .source("General hydration guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.HYDRATION_MEETS_BASELINE, HYDRATION,
                "Your reported water intake meets the general 2-litre screening baseline. Adjust for heat, activity, and individual needs.")
                .priority(DIRECT)
                .rule("No fluid-restriction concern and water intake is TWO_TO_THREE_LITRES or MORE_THAN_3_LITRES.")
                .source("General hydration guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.HYDRATION_AWARENESS, HYDRATION,
                "Keep water visible and sip across the day rather than waiting until you feel very thirsty.")
                .priority(CONTEXTUAL)
                .rule("No fluid-restriction concern is present.")
                .source("General hydration guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.SLEEP_SHORT, SLEEP,
                "Your reported sleep is shorter than the commonly recommended adult range. Try a consistent wind-down routine and protect enough time for sleep.")
                .priority(DIRECT)
                .rule("Sleep duration is LESS_THAN_5_HOURS or FIVE_TO_SIX_HOURS.")
                .source("General adult sleep-duration guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.SLEEP_IN_RANGE, SLEEP,
                "Your reported sleep is within the commonly recommended adult range. Keep a consistent schedule to protect it.")
                .priority(DIRECT)
                .rule("Sleep duration is SEVEN_TO_EIGHT_HOURS.")
                .source("General adult sleep-duration guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.SLEEP_LONG, SLEEP,
                "Your reported sleep is longer than 8 hours. Longer sleep needs vary; if you often feel unrested, consider discussing it with a clinician.")
                .priority(DIRECT)
                .rule("Sleep duration is MORE_THAN_8_HOURS.")
                .source("General adult sleep-duration guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.SLEEP_CONSISTENT_SCHEDULE, SLEEP,
                "A consistent sleep and wake time, including weekends where possible, can support better sleep quality and daytime energy.")
                .priority(DIRECT)
                .rule("regularSleepSchedule is false.")
                .source("General sleep-hygiene guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.PA_GRADUAL_START, PHYSICAL_ACTIVITY,
                "Build activity gradually. Short walks or brief movement breaks are a safe start, and consistency matters more than intensity at first.")
                .priority(DIRECT)
                .rule("Physical activity is SEDENTARY or LIGHT, frequency is NEVER or ONE_TO_TWO_DAYS, or daily steps are below 5000.")
                .source("General physical-activity guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.PA_MEETS_GUIDELINE, PHYSICAL_ACTIVITY,
                "Your reported activity meets the commonly cited 150-minute weekly adult guideline. Keep it varied with aerobic activity, strength work, and easier days.")
                .priority(DIRECT)
                .rule("Weekly exercise minutes are at least 150.")
                .source("General adult physical-activity guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.PA_MAINTAIN, PHYSICAL_ACTIVITY,
                "Keep a comfortable mix of movement across the week and add variety when it feels sustainable.")
                .priority(GENERAL)
                .rule("Activity does not trigger the gradual-start or 150-minute rules.")
                .source("General physical-activity guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.PA_LOW_IMPACT_MEDICAL, PHYSICAL_ACTIVITY,
                "With the health condition(s) you reported, favour low-impact activity and avoid sudden increases in intensity unless your clinician agrees.")
                .priority(RecommendationPriority.MEDICAL_SAFETY)
                .rule("HEART_DISEASE, HIGH_BLOOD_PRESSURE, ASTHMA, or a fluid-balance concern is present.")
                .source("General clinical activity-safety guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.PA_STEPS, PHYSICAL_ACTIVITY,
                "Adding steps in small increments, such as a short walk after meals, can help; 10,000 steps is illustrative, not a medical target.")
                .priority(DIRECT)
                .rule("Daily steps are below 6000.")
                .source("General step-count guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.PA_STRENGTH, PHYSICAL_ACTIVITY,
                "Include muscle-strengthening activity a couple of days a week, adapted to your ability and any medical guidance.")
                .priority(GENERAL)
                .rule("No limiting medical condition is present.")
                .source("General adult physical-activity guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.RECOVERY_REST_DAYS, RECOVERY,
                "You reported frequent training. Include at least one easier or rest day each week to support recovery and reduce injury risk.")
                .priority(DIRECT)
                .rule("Exercise frequency is FIVE_TO_SIX_DAYS or DAILY.")
                .source("General recovery guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.AGE_65_STRENGTH_BALANCE, HEALTHY_AGEING,
                "For older adults, regular strength and balance activities, adequate protein, and routine check-ups support healthy ageing and independence.")
                .priority(DIRECT)
                .rule("Age is 65 or older.")
                .source("General healthy-ageing guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.GEN_SUSTAINABLE_HABITS, NUTRITION,
                "Small, consistent habits such as balanced meals, regular movement, sleep, and stress management are usually more sustainable than drastic changes.")
                .priority(GENERAL)
                .rule("Always available as a general fallback.")
                .source("General behaviour-change guidance")
                .build());

        add(map, Recommendation.builder(RecommendationIds.GEN_MEDICAL_DISCLAIMER, MEDICAL_SAFETY,
                "These suggestions are general information, not medical advice. Discuss significant diet, activity, or weight changes with a qualified professional.")
                .priority(GENERAL)
                .rule("Always available as a general fallback.")
                .source("General health-information disclaimer")
                .build());

        return map;
    }

    private static void add(Map<String, Recommendation> map, Recommendation recommendation) {
        map.put(recommendation.getId(), recommendation);
    }
}
