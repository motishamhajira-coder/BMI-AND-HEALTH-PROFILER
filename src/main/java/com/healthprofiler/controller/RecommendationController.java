package com.healthprofiler.controller;

import com.healthprofiler.dto.RecommendationRequest;
import com.healthprofiler.dto.RecommendationResponse;
import com.healthprofiler.service.RecommendationEngine;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/recommendations")
public class RecommendationController {

    private final RecommendationEngine recommendationEngine;

    public RecommendationController(RecommendationEngine recommendationEngine) {
        this.recommendationEngine = recommendationEngine;
    }

    @PostMapping("/generate")
    public ResponseEntity<RecommendationResponse> generate(
            @Valid @RequestBody RecommendationRequest request) {
        return ResponseEntity.ok(recommendationEngine.generate(request));
    }
}
