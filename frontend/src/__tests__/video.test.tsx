import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { VideoDetectionResult } from "@/components/video/VideoDetectionResult";
import { VideoFinalAssessment } from "@/components/video/VideoFinalAssessment";

describe("Shinigami Video Components", () => {
  it("renders the three-class detection badge for a deepfake prediction", () => {
    render(
      <MemoryRouter>
        <VideoDetectionResult
          hasVideo={true}
          isRunning={false}
          selectedModelName="EfficientNet-B0 + BiLSTM"
          detection={{
            status: "completed",
            model_id: "efficientnet_bilstm",
            model_name: "EfficientNet-B0 + BiLSTM",
            media_type: "video",
            predicted_class: "deepfake",
            class_probabilities: { authentic: 0.05, deepfake: 0.9, ai_generated: 0.05 },
            final_assessment: "likely_deepfake",
            calibration_status: "not_fitted",
            thresholds: { min_class_score: 0.75, min_class_margin: 0.15 },
            sampled_frames: 16,
            analyzed_clips: 1,
            valid_coverage: 1.0,
            inference_device: "cpu",
            timeline_available: true,
            explainability_available: false,
            clip_predictions: [],
            limitations: [],
            warnings: [],
            error: null,
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText("DEEPFAKE")).toBeInTheDocument();
  });

  it("renders the model-not-configured state clearly", () => {
    render(
      <MemoryRouter>
        <VideoDetectionResult
          hasVideo={true}
          isRunning={false}
          detection={{
            status: "model_not_configured",
            model_id: "efficientnet_bilstm",
            model_name: "EfficientNet-B0 + BiLSTM",
            media_type: "video",
            predicted_class: null,
            class_probabilities: {},
            final_assessment: "inconclusive",
            calibration_status: "not_fitted",
            thresholds: {},
            sampled_frames: 0,
            analyzed_clips: 0,
            valid_coverage: 0,
            inference_device: "cpu",
            timeline_available: false,
            explainability_available: false,
            clip_predictions: [],
            limitations: [],
            warnings: ["Video model checkpoint is not configured."],
            error: "missing_checkpoint",
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText("MODEL NOT CONFIGURED")).toBeInTheDocument();
  });

  it("renders the final assessment label with review recommendation", () => {
    render(
      <MemoryRouter>
        <VideoFinalAssessment
          assessment={{
            assessment: "inconclusive_review_recommended",
            display_label: "Inconclusive · Review Recommended",
            requires_review: true,
            rationale: "Model checkpoint unavailable.",
            supporting_evidence: [],
            conflicting_evidence: [],
            limitations: [],
          }}
          explanation={null}
          report={null}
        />
      </MemoryRouter>
    );
    expect(screen.getAllByText(/REVIEW RECOMMENDED/i).length).toBeGreaterThanOrEqual(1);
  });
});
