import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AgentActivityCard } from "@/components/analysis/AgentActivityCard";
import { DetectionResultCard } from "@/components/analysis/DetectionResultCard";
import { FinalAssessmentCard } from "@/components/analysis/FinalAssessmentCard";
import { GradCAMCard } from "@/components/analysis/GradCAMCard";
import { MetadataProvenanceCard } from "@/components/analysis/MetadataProvenanceCard";
import { ThemeSelector } from "@/components/layout/ThemeSelector";
import { ErrorState } from "@/components/shared/UIPrimitives";
import { EnhancementPage } from "@/pages/EnhancementPage";
import { HistoryPage } from "@/pages/HistoryPage";
import { useAppStore } from "@/stores/useAppStore";

describe("Shinigami Frontend Components", () => {
  it("renders probability ring with actual result and unavailable state", () => {
    const { rerender } = render(
      <DetectionResultCard detection={null} hasImage={false} isRunning={false} />
    );
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Not analyzed")).toBeInTheDocument();

    rerender(
      <DetectionResultCard
        hasImage={true}
        isRunning={false}
        detection={{
          status: "completed",
          model_id: "efficientnet_b0",
          model_name: "EfficientNet-B0",
          model_version: "1.0",
          prediction: "likely_ai_generated",
          authentic_probability: 0.14,
          ai_probability: 0.86,
          calibration_status: "uncalibrated",
          thresholds: { authentic: 0.25, ai_generated: 0.75 },
          device: "cpu",
          limitations: ["Test limitation"],
          warnings: [],
        }}
      />
    );
    expect(screen.getAllByText("86.0%").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("LIKELY AI-GENERATED")).toBeInTheDocument();
  });

  it("renders model not configured state clearly", () => {
    render(
      <DetectionResultCard
        hasImage={true}
        isRunning={false}
        detection={{
          status: "model_not_configured",
          model_id: "convnext_tiny",
          model_name: "ConvNeXt-Tiny",
          calibration_status: "uncalibrated",
          thresholds: { authentic: 0.25, ai_generated: 0.75 },
          device: "cpu",
          limitations: [],
          warnings: [],
          error: "Checkpoint missing",
        }}
      />
    );
    expect(screen.getAllByText(/MODEL NOT CONFIGURED/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Checkpoint missing/i)).toBeInTheDocument();
  });

  it("updates Grad-CAM overlay opacity slider and shows warning", () => {
    render(
      <GradCAMCard
        originalUrl="data:image/png;base64,iVBORw0KGgo="
        explainability={{
          status: "completed",
          method: "Grad-CAM",
          target_class: "ai_generated",
          target_layer: "features[-1]",
          heatmap_url: "data:image/png;base64,iVBORw0KGgo=",
          overlay_url: "data:image/png;base64,iVBORw0KGgo=",
          colormap: "inferno",
          overlay_opacity: 0.6,
          influential_regions: ["central region"],
          limitations: [],
          warning_banner: "",
        }}
      />
    );
    const slider = screen.getByLabelText("Grad-CAM overlay opacity") as HTMLInputElement;
    fireEvent.change(slider, { target: { value: "85" } });
    expect(useAppStore.getState().overlayOpacity).toBe(85);
    expect(
      screen.getByText(/does not independently prove that these regions are AI-generated/i)
    ).toBeInTheDocument();
  });

  it("renders all 6 agents and expands agent details", () => {
    render(
      <AgentActivityCard
        agents={[
          {
            agent_id: "detection_agent",
            agent_name: "Detection Agent",
            status: "completed",
            duration_ms: 120,
            task: "Run inference",
            responsibilities: [],
            tools_executed: ["PyTorchInference"],
            output_summary: "Inference completed",
            evidence_ids: [],
            warnings: [],
          },
        ]}
      />
    );
    expect(screen.getByText("Detection Agent")).toBeInTheDocument();
    expect(screen.getByText("Report Agent")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Detection Agent"));
    expect(screen.getByText("PyTorchInference")).toBeInTheDocument();
  });

  it("renders metadata summary and opens all metadata modal", () => {
    render(
      <MemoryRouter>
        <MetadataProvenanceCard
          standaloneMetadata={{
            exif: { Make: "Canon" },
            summary_pills: {
              camera: { label: "Canon", status: "available" },
              capture_date: { label: "Not available", status: "not_available" },
              editing_software: { label: "Not available", status: "not_available" },
              gps: { label: "None found", status: "none_found" },
              c2pa_manifest: { label: "None found", status: "none_found" },
              digital_signature: { label: "None found", status: "none_found" },
              iptc_xmp: { label: "None found", status: "none_found" },
              source: { label: "Unverified", status: "unverified" },
            },
          }}
        />
      </MemoryRouter>
    );
    fireEvent.click(screen.getByText("View All Metadata"));
    expect(screen.getByText(/All Extracted Metadata/i)).toBeInTheDocument();
  });

  it("switches themes via ThemeSelector", () => {
    render(<ThemeSelector />);
    fireEvent.click(screen.getByLabelText("Select Solar Orange theme"));
    expect(document.documentElement.getAttribute("data-theme")).toBe("solar-orange");
  });

  it("disables PDF/JSON downloads when artifacts do not exist and renders ErrorState", () => {
    const { container } = render(
      <>
        <FinalAssessmentCard
          analysis={{
            analysis_id: "ana_1",
            image_id: "img_1",
            image_variant: "original",
            is_demo: false,
            status: "partial",
            created_at: new Date().toISOString(),
            agent_executions: [],
            evidence_items: [],
            assessment: {
              classification: "inconclusive",
              display_label: "Inconclusive",
              requires_review: true,
              rationale: "No model configured.",
              supporting_evidence: [],
              conflicting_evidence: [],
              limitations: ["Limitation A"],
            },
            report: { report_id: null, pdf_available: false, json_available: false },
            warnings: [],
            errors: [],
          }}
        />
        <ErrorState message="Backend offline" />
      </>
    );
    const pdfAnchor = container.querySelector('a[href]') as HTMLAnchorElement | null;
    expect(pdfAnchor).toBeNull();
    expect(screen.getByText("Backend offline")).toBeInTheDocument();
  });

  it("renders EnhancementPage comparison slider and updates enhancement controls", () => {
    useAppStore.setState({
      activeImage: {
        image_id: "img_test",
        filename: "sample.png",
        format: "PNG",
        mime_type: "image/png",
        size_bytes: 1024,
        width: 256,
        height: 256,
        megapixels: 0.065,
        aspect_ratio: "1:1",
        sha256: "abc",
        variant_type: "original",
        preview_url: "data:image/png;base64,iVBORw0KGgo=",
        created_at: new Date().toISOString(),
      },
    });
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <EnhancementPage />
        </MemoryRouter>
      </QueryClientProvider>
    );
    expect(screen.getByRole("slider", { name: /comparison divider/i })).toBeInTheDocument();
    const amountSliders = screen.getAllByRole("slider");
    expect(amountSliders.length).toBeGreaterThanOrEqual(4);
  });

  it("renders HistoryPage filter controls", () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HistoryPage />
        </MemoryRouter>
      </QueryClientProvider>
    );
    expect(screen.getByPlaceholderText(/Search filename/i)).toBeInTheDocument();
    expect(screen.getByDisplayValue("All Assessments")).toBeInTheDocument();
  });
});
