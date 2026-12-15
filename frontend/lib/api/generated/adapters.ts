/** Generated from adapters.openapi.json. Run npm run generate:adapter-types; do not edit. */
export interface paths {
    "/api/companies/{company_id}/financial-period-history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Financial Period History */
        get: operations["get_financial_period_history_api_companies__company_id__financial_period_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/documents/{document_id}/extract": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Document Extract */
        post: operations["document_extract_api_companies__company_id__source_adapters_documents__document_id__extract_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/india-filings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** India Filings */
        post: operations["india_filings_api_companies__company_id__source_adapters_india_filings_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/sec-facts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sec Facts */
        post: operations["sec_facts_api_companies__company_id__source_adapters_sec_facts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/transcript": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Transcript */
        post: operations["transcript_api_companies__company_id__source_adapters_transcript_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/transcript-research": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Issuer Transcript View */
        get: operations["issuer_transcript_view_api_companies__company_id__source_adapters_transcript_research_get"];
        put?: never;
        /** Issuer Transcript Poll */
        post: operations["issuer_transcript_poll_api_companies__company_id__source_adapters_transcript_research_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/transcript-research/reviews": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Issuer Transcript Review */
        post: operations["issuer_transcript_review_api_companies__company_id__source_adapters_transcript_research_reviews_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/companies/{company_id}/source-adapters/transcript-research/schedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Issuer Transcript Schedule */
        put: operations["issuer_transcript_schedule_api_companies__company_id__source_adapters_transcript_research_schedule_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/{provider}/corporate-actions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter Actions */
        post: operations["adapter_actions_api_data_adapters__provider__corporate_actions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/{provider}/dated-quote": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter Dated Quote */
        post: operations["adapter_dated_quote_api_data_adapters__provider__dated_quote_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/{provider}/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter History */
        post: operations["adapter_history_api_data_adapters__provider__history_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/{provider}/quote": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter Quote */
        post: operations["adapter_quote_api_data_adapters__provider__quote_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/{provider}/reference": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter Reference */
        post: operations["adapter_reference_api_data_adapters__provider__reference_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/calendars/schedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter Calendar */
        post: operations["adapter_calendar_api_data_adapters_calendars_schedule_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/identity/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Reviewed Identity History */
        get: operations["reviewed_identity_history_api_data_adapters_identity_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/identity/openfigi": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Adapter Identity */
        post: operations["adapter_identity_api_data_adapters_identity_openfigi_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Source Jobs */
        get: operations["list_source_jobs_api_data_adapters_jobs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/jobs/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Source Job */
        get: operations["read_source_job_api_data_adapters_jobs__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/jobs/{job_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel Source Job */
        post: operations["cancel_source_job_api_data_adapters_jobs__job_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/jobs/openfigi": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Submit Source Job */
        post: operations["submit_source_job_api_data_adapters_jobs_openfigi_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/jobs/worker-status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source Worker Status */
        get: operations["source_worker_status_api_data_adapters_jobs_worker_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/data-adapters/market-evidence": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Reviewed Market Evidence */
        get: operations["reviewed_market_evidence_api_data_adapters_market_evidence_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/allocation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Allocation */
        post: operations["allocation_api_research_lab_allocation_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/capabilities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Research Capabilities */
        get: operations["research_capabilities_api_research_lab_capabilities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/peers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Peers */
        post: operations["peers_api_research_lab_peers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/portfolio-history/{portfolio_id}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Portfolio History Run */
        post: operations["portfolio_history_run_api_research_lab_portfolio_history__portfolio_id__runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/presets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Presets */
        get: operations["list_presets_api_research_lab_presets_get"];
        put?: never;
        /** Save Preset */
        post: operations["save_preset_api_research_lab_presets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/presets/{preset_id}/replay": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Replay Preset */
        post: operations["replay_preset_api_research_lab_presets__preset_id__replay_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/report": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Report */
        post: operations["report_api_research_lab_report_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Runs */
        get: operations["runs_api_research_lab_runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Run */
        get: operations["run_api_research_lab_runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/runs/{run_id}/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Export */
        get: operations["export_api_research_lab_runs__run_id__export_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/runs/{run_id}/report.html": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Html Report */
        get: operations["html_report_api_research_lab_runs__run_id__report_html_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lab/simulation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Simulation */
        post: operations["simulation_api_research_lab_simulation_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lists": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Research Lists */
        get: operations["list_research_lists_api_research_lists_get"];
        put?: never;
        /** Create Research List */
        post: operations["create_research_list_api_research_lists_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lists/{list_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Research List */
        get: operations["read_research_list_api_research_lists__list_id__get"];
        /** Replace Research List */
        put: operations["replace_research_list_api_research_lists__list_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/research-lists/{list_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Archive Research List */
        patch: operations["archive_research_list_api_research_lists__list_id__archive_patch"];
        trace?: never;
    };
    "/api/source-adapters": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source Capabilities */
        get: operations["source_capabilities_api_source_adapters_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/source-adapters/fred-vintage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Fred Vintage */
        post: operations["fred_vintage_api_source_adapters_fred_vintage_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/valuation/relative/saved-models/{model_id}/published-peers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Published Peer Comparison */
        get: operations["get_published_peer_comparison_api_valuation_relative_saved_models__model_id__published_peers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/evaluations/ai/brief-source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Brief Evaluation Suite */
        get: operations["read_brief_evaluation_suite_evaluations_ai_brief_source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/evaluations/ai/brief-source/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Run Brief Evaluation */
        post: operations["run_brief_evaluation_evaluations_ai_brief_source_runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/portfolios/{portfolio_id}/research-inputs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Portfolio Research Inputs */
        get: operations["portfolio_research_inputs_portfolios__portfolio_id__research_inputs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/search/evidence/passages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Search Original Passages */
        get: operations["search_original_passages_search_evidence_passages_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/search/evidence/passages/{passage_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Open Original Passage */
        get: operations["open_original_passage_search_evidence_passages__passage_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AdapterActionRequest */
        AdapterActionRequest: {
            /** Currency */
            currency?: string | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Exchange */
            exchange?: string | null;
            /** Market */
            market: string;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /** Ticker */
            ticker: string;
        };
        /** AdapterActionsResult */
        AdapterActionsResult: {
            /** Actions */
            actions?: components["schemas"]["CorporateActionEvidence"][];
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "complete" | "partial" | "empty";
            /** Gaps */
            gaps?: components["schemas"]["AdapterCoverageGap"][];
            /** Warnings */
            warnings?: string[];
        };
        /** AdapterCapability */
        AdapterCapability: {
            /** Available */
            available: boolean;
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Reason */
            reason?: string | null;
            /** Version */
            version?: string | null;
        };
        /** AdapterCoverageGap */
        AdapterCoverageGap: {
            /** Code */
            code: string;
            /** End Date */
            end_date?: string | null;
            /** Reported Series */
            reported_series?: string | null;
            /**
             * Retryable
             * @default false
             */
            retryable?: boolean;
            /**
             * Scope
             * @default prices
             * @enum {string}
             */
            scope?: "prices" | "actions";
            /** Start Date */
            start_date?: string | null;
        };
        /** AdapterDatedQuoteRequest */
        AdapterDatedQuoteRequest: {
            /** Currency */
            currency?: string | null;
            /** Exchange */
            exchange?: string | null;
            /** Market */
            market: string;
            /**
             * Requested Date
             * Format: date
             */
            requested_date: string;
            /** Ticker */
            ticker: string;
        };
        /** AdapterDatedQuoteResult */
        AdapterDatedQuoteResult: {
            /**
             * Actual Date
             * Format: date
             */
            actual_date: string;
            point: components["schemas"]["MarketHistoryResult"];
            /**
             * Previous Session Substitution
             * @default false
             */
            previous_session_substitution?: boolean;
            /**
             * Requested Date
             * Format: date
             */
            requested_date: string;
        };
        /**
         * AdapterHistoryRequest
         * @description Inclusive dates; distinct from the legacy trailing-days request.
         */
        AdapterHistoryRequest: {
            /**
             * Adjustment
             * @default provider
             * @enum {string}
             */
            adjustment?: "provider" | "unadjusted" | "split_adjusted";
            /** Currency */
            currency?: string | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Exchange */
            exchange?: string | null;
            /** Market */
            market: string;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /** Ticker */
            ticker: string;
        };
        /** AdapterHistoryResult */
        AdapterHistoryResult: {
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "complete" | "partial" | "empty";
            /** Gaps */
            gaps?: components["schemas"]["AdapterCoverageGap"][];
            /** Points */
            points?: components["schemas"]["MarketHistoryResult"][];
            /**
             * Requested End
             * Format: date
             */
            requested_end: string;
            /**
             * Requested Start
             * Format: date
             */
            requested_start: string;
            /** Warnings */
            warnings?: string[];
        };
        /** AllocationRequest */
        AllocationRequest: {
            /** Annual Expected Returns */
            annual_expected_returns?: {
                [key: string]: number;
            } | null;
            /** Baseline Weights */
            baseline_weights?: {
                [key: string]: number;
            } | null;
            /**
             * Covariance
             * @default ledoit_wolf
             * @enum {string}
             */
            covariance?: "ledoit_wolf" | "sample";
            dataset: components["schemas"]["ResearchDataset"];
            /** Groups */
            groups?: components["schemas"]["GroupConstraint"][];
            /** Max Turnover */
            max_turnover?: number | null;
            /**
             * Max Weight
             * @default 1
             */
            max_weight?: number;
            /**
             * Min Weight
             * @default 0
             */
            min_weight?: number;
            /**
             * Objective
             * @default min_volatility
             * @enum {string}
             */
            objective?: "min_volatility" | "max_sharpe" | "hrp" | "equal_weight";
            /**
             * Risk Free Rate
             * @default 0.04
             */
            risk_free_rate?: number;
        };
        /** ApiErrorDetail */
        ApiErrorDetail: {
            /** Code */
            code: string;
            /** Field */
            field?: string | null;
            /** Message */
            message: string;
            /** Processing Run Id */
            processing_run_id?: number | null;
            /** Provider */
            provider?: string | null;
            /**
             * Retryable
             * @default false
             */
            retryable?: boolean;
            /** Target */
            target?: string | null;
        };
        /** ApiMeta */
        ApiMeta: {
            /**
             * Confidence
             * @default medium
             */
            confidence?: string;
            /**
             * Is Mock
             * @default false
             */
            is_mock?: boolean;
            /**
             * Is Stale
             * @default false
             */
            is_stale?: boolean;
            /** Last Updated */
            last_updated?: string | null;
            /** Processing Time Ms */
            processing_time_ms?: number | null;
            /** Request Id */
            request_id?: string | null;
            /**
             * Source
             * @default internal
             */
            source?: string;
            /**
             * Status
             * @default success
             */
            status?: string;
            /** Warnings */
            warnings?: string[];
        };
        /** ApiResponse */
        ApiResponse: {
            /** Data */
            data?: unknown | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[BriefEvaluationBasis] */
        ApiResponse_BriefEvaluationBasis_: {
            data?: components["schemas"]["BriefEvaluationBasis"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[AdapterActionsResult]] */
        ApiResponse_DataAdapterReceipt_AdapterActionsResult__: {
            data?: components["schemas"]["DataAdapterReceipt_AdapterActionsResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[AdapterDatedQuoteResult]] */
        ApiResponse_DataAdapterReceipt_AdapterDatedQuoteResult__: {
            data?: components["schemas"]["DataAdapterReceipt_AdapterDatedQuoteResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[AdapterHistoryResult]] */
        ApiResponse_DataAdapterReceipt_AdapterHistoryResult__: {
            data?: components["schemas"]["DataAdapterReceipt_AdapterHistoryResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[CalendarScheduleResult]] */
        ApiResponse_DataAdapterReceipt_CalendarScheduleResult__: {
            data?: components["schemas"]["DataAdapterReceipt_CalendarScheduleResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[IdentityMappingResult]] */
        ApiResponse_DataAdapterReceipt_IdentityMappingResult__: {
            data?: components["schemas"]["DataAdapterReceipt_IdentityMappingResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[MarketQuoteResult]] */
        ApiResponse_DataAdapterReceipt_MarketQuoteResult__: {
            data?: components["schemas"]["DataAdapterReceipt_MarketQuoteResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[DataAdapterReceipt[SecurityReferenceResult]] */
        ApiResponse_DataAdapterReceipt_SecurityReferenceResult__: {
            data?: components["schemas"]["DataAdapterReceipt_SecurityReferenceResult_"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[EvaluationRunRead] */
        ApiResponse_EvaluationRunRead_: {
            data?: components["schemas"]["EvaluationRunRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[FinancialPeriodHistoryPage] */
        ApiResponse_FinancialPeriodHistoryPage_: {
            data?: components["schemas"]["FinancialPeriodHistoryPage"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[IdentityHistoryResult] */
        ApiResponse_IdentityHistoryResult_: {
            data?: components["schemas"]["IdentityHistoryResult"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[list[ResearchPresetRead]] */
        ApiResponse_list_ResearchPresetRead__: {
            /** Data */
            data?: components["schemas"]["ResearchPresetRead"][] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[list[ResearchRunSummary]] */
        ApiResponse_list_ResearchRunSummary__: {
            /** Data */
            data?: components["schemas"]["ResearchRunSummary"][] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[list[SourceAdapterCapability]] */
        ApiResponse_list_SourceAdapterCapability__: {
            /** Data */
            data?: components["schemas"]["SourceAdapterCapability"][] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[list[SourceJobSummary]] */
        ApiResponse_list_SourceJobSummary__: {
            /** Data */
            data?: components["schemas"]["SourceJobSummary"][] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[MarketEvidenceRead] */
        ApiResponse_MarketEvidenceRead_: {
            data?: components["schemas"]["MarketEvidenceRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[PassageHit] */
        ApiResponse_PassageHit_: {
            data?: components["schemas"]["PassageHit"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[PassageSearchRead] */
        ApiResponse_PassageSearchRead_: {
            data?: components["schemas"]["PassageSearchRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[PortfolioResearchInputs] */
        ApiResponse_PortfolioResearchInputs_: {
            data?: components["schemas"]["PortfolioResearchInputs"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[ResearchCapabilities] */
        ApiResponse_ResearchCapabilities_: {
            data?: components["schemas"]["ResearchCapabilities"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[ResearchListPage] */
        ApiResponse_ResearchListPage_: {
            data?: components["schemas"]["ResearchListPage"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[ResearchListRead] */
        ApiResponse_ResearchListRead_: {
            data?: components["schemas"]["ResearchListRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[ResearchPresetRead] */
        ApiResponse_ResearchPresetRead_: {
            data?: components["schemas"]["ResearchPresetRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[ResearchRunResult] */
        ApiResponse_ResearchRunResult_: {
            data?: components["schemas"]["ResearchRunResult"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[SourceAdapterResult] */
        ApiResponse_SourceAdapterResult_: {
            data?: components["schemas"]["SourceAdapterResult"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[SourceJobRead] */
        ApiResponse_SourceJobRead_: {
            data?: components["schemas"]["SourceJobRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[SourceWorkerStatus] */
        ApiResponse_SourceWorkerStatus_: {
            data?: components["schemas"]["SourceWorkerStatus"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[TranscriptResearchRead] */
        ApiResponse_TranscriptResearchRead_: {
            data?: components["schemas"]["TranscriptResearchRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[TranscriptReviewRead] */
        ApiResponse_TranscriptReviewRead_: {
            data?: components["schemas"]["TranscriptReviewRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** ApiResponse[TranscriptScheduleRead] */
        ApiResponse_TranscriptScheduleRead_: {
            data?: components["schemas"]["TranscriptScheduleRead"] | null;
            /** Errors */
            errors?: components["schemas"]["ApiErrorDetail"][];
            meta?: components["schemas"]["ApiMeta"];
        };
        /** BriefEvaluationBasis */
        BriefEvaluationBasis: {
            /** Case Counts */
            case_counts: {
                [key: string]: number;
            };
            /** Label Receipt */
            label_receipt: string;
            /** Label Receipt Sha256 */
            label_receipt_sha256: string;
            /** Limitations */
            limitations: string[];
            /** Prompt Version */
            prompt_version: string;
            /** Suite Sha256 */
            suite_sha256: string;
            /** Suite Version */
            suite_version: string;
            /** Workflow Sha256 */
            workflow_sha256: string;
        };
        /** BriefEvaluationRequest */
        BriefEvaluationRequest: {
            /** Expected Suite Sha256 */
            expected_suite_sha256: string;
        };
        /** CalendarExchangeNotice */
        CalendarExchangeNotice: {
            /** Closes At */
            closes_at?: string | null;
            /** Exchange */
            exchange: string;
            /** Notice Id */
            notice_id: string;
            /**
             * Observed On
             * Format: date
             */
            observed_on: string;
            /** Opens At */
            opens_at?: string | null;
            /**
             * Published On
             * Format: date
             */
            published_on: string;
            /** Reviewed Via Url */
            reviewed_via_url?: string | null;
            /**
             * Session Date
             * Format: date
             */
            session_date: string;
            /** Session Scope */
            session_scope: string;
            /** Source Url */
            source_url: string;
            /**
             * Status
             * @enum {string}
             */
            status: "closed" | "scheduled" | "times_pending";
        };
        /** CalendarScheduleRequest */
        CalendarScheduleRequest: {
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /**
             * Exchange
             * @enum {string}
             */
            exchange: "XNYS" | "XNAS" | "XNSE" | "XBOM";
            /** Observed As Of */
            observed_as_of?: string | null;
            /** Overrides */
            overrides?: components["schemas"]["CalendarSessionOverride"][];
            /** Published As Of */
            published_as_of?: string | null;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
        };
        /** CalendarScheduleResult */
        CalendarScheduleResult: {
            /**
             * Basis
             * @default library_with_notices
             * @enum {string}
             */
            basis?: "library_with_notices" | "dated_notices";
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "complete" | "partial";
            /**
             * Coverage End
             * Format: date
             */
            coverage_end: string;
            /**
             * Coverage Start
             * Format: date
             */
            coverage_start: string;
            /** Exchange */
            exchange: string;
            /** Library Version */
            library_version: string | null;
            /** Notice Catalog Version */
            notice_catalog_version: string;
            /** Notices */
            notices?: components["schemas"]["CalendarExchangeNotice"][];
            /** Override Hash */
            override_hash: string;
            /** Sessions */
            sessions: components["schemas"]["CalendarSession"][];
            /** Timezone */
            timezone: string;
            /** Unverified Dates */
            unverified_dates?: string[];
            /** Warnings */
            warnings: string[];
        };
        /** CalendarSession */
        CalendarSession: {
            /**
             * Closes At
             * Format: date-time
             */
            closes_at: string;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Interruptions */
            interruptions?: [
                string,
                string
            ][];
            /**
             * Opens At
             * Format: date-time
             */
            opens_at: string;
            /**
             * Session Scope
             * @default Cash equity regular session
             */
            session_scope?: string;
            /**
             * Source
             * @default library
             * @enum {string}
             */
            source?: "library" | "user_source_override" | "exchange_notice";
            /** Source Url */
            source_url?: string | null;
        };
        /** CalendarSessionOverride */
        CalendarSessionOverride: {
            /**
             * Closed
             * @default false
             */
            closed?: boolean;
            /** Closes At */
            closes_at?: string | null;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Opens At */
            opens_at?: string | null;
            /** Reason */
            reason: string;
            /** Source Url */
            source_url: string;
        };
        /** CorporateActionEvidence */
        CorporateActionEvidence: {
            /**
             * Action Type
             * @enum {string}
             */
            action_type: "split" | "bonus" | "dividend" | "other";
            /** Announcement Date */
            announcement_date?: string | null;
            /** Cash Amount */
            cash_amount?: string | null;
            /** Currency */
            currency?: string | null;
            /** Description */
            description: string;
            /** Ex Date */
            ex_date?: string | null;
            /** Exchange */
            exchange?: string | null;
            /** Execution Date */
            execution_date?: string | null;
            /** Market */
            market: string;
            /** New Shares */
            new_shares?: string | null;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Old Shares */
            old_shares?: string | null;
            /** Payment Date */
            payment_date?: string | null;
            /** Provider */
            provider: string;
            /** Provider Record Id */
            provider_record_id?: string | null;
            /** Publication Time */
            publication_time?: string | null;
            /** Record Date */
            record_date?: string | null;
            /** Source Locator */
            source_locator: string;
            /** Source Response Hash */
            source_response_hash: string;
            /** Ticker */
            ticker: string;
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[AdapterActionsResult] */
        DataAdapterReceipt_AdapterActionsResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["AdapterActionsResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[AdapterDatedQuoteResult] */
        DataAdapterReceipt_AdapterDatedQuoteResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["AdapterDatedQuoteResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[AdapterHistoryResult] */
        DataAdapterReceipt_AdapterHistoryResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["AdapterHistoryResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[CalendarScheduleResult] */
        DataAdapterReceipt_CalendarScheduleResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["CalendarScheduleResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[IdentityMappingResult] */
        DataAdapterReceipt_IdentityMappingResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["IdentityMappingResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[MarketQuoteResult] */
        DataAdapterReceipt_MarketQuoteResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["MarketQuoteResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DataAdapterReceipt[SecurityReferenceResult] */
        DataAdapterReceipt_SecurityReferenceResult_: {
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id: number;
            /** Provider */
            provider: string;
            result: components["schemas"]["SecurityReferenceResult"];
            /** Source Document Ids */
            source_document_ids?: number[];
            /** Warnings */
            warnings?: string[];
        };
        /** DocumentExtractionRequest */
        DocumentExtractionRequest: {
            /**
             * Adapter
             * @enum {string}
             */
            adapter: "camelot" | "docling" | "marker";
            /** Pages */
            pages: number[];
        };
        /** EvaluationRunRead */
        EvaluationRunRead: {
            /** Completed At */
            completed_at?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Evaluation Type */
            evaluation_type: string;
            /** Id */
            id: number;
            /** Report Json */
            report_json?: {
                [key: string]: unknown;
            } | null;
            /** Run Name */
            run_name: string;
            /** Status */
            status: string;
        };
        /** FinancialPeriodHistoryPage */
        FinancialPeriodHistoryPage: {
            /** Items */
            items: components["schemas"]["FinancialPeriodHistoryRead"][];
            /** Next Before Id */
            next_before_id: number | null;
        };
        /** FinancialPeriodHistoryRead */
        FinancialPeriodHistoryRead: {
            /** Accession */
            accession: string;
            /** Accounting Basis */
            accounting_basis: string;
            /** Candidate Id */
            candidate_id: number;
            /** Cik */
            cik: string;
            /**
             * Claim Type
             * @enum {string}
             */
            claim_type: "Fact" | "Mock Data" | "User Assumption";
            /** Company Id */
            company_id: number;
            /** Companyfacts Document Id */
            companyfacts_document_id: number;
            /** Consolidation Scope */
            consolidation_scope: string;
            /** Currency */
            currency: string | null;
            /** Duration Days */
            duration_days: number | null;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Filing Document Id */
            filing_document_id: number;
            /** Fiscal Quarter */
            fiscal_quarter: number | null;
            /** Fiscal Year */
            fiscal_year: number;
            /** Form */
            form: string;
            /** Id */
            id: number;
            /** Metric Code */
            metric_code: string;
            /**
             * Period Type
             * @enum {string}
             */
            period_type: "quarterly" | "ytd" | "transition" | "instant";
            /**
             * Published On
             * Format: date
             */
            published_on: string;
            /** Raw Document Id */
            raw_document_id: number;
            /**
             * Recorded At
             * Format: date-time
             */
            recorded_at: string;
            /** Revision Number */
            revision_number: number;
            /** Source Locator */
            source_locator: {
                [key: string]: unknown;
            };
            /** Source Url */
            source_url: string;
            /** Start */
            start: string | null;
            /** Unit */
            unit: string;
            /** Value */
            value: number;
        };
        /** FredVintageRequest */
        FredVintageRequest: {
            /**
             * As Of
             * Format: date
             */
            as_of: string;
            /**
             * Max Pages
             * @default 5
             */
            max_pages?: number;
            /**
             * Mode
             * @default as_of
             * @enum {string}
             */
            mode?: "as_of" | "initial_release";
            /**
             * Observation End
             * Format: date
             */
            observation_end: string;
            /**
             * Observation Start
             * Format: date
             */
            observation_start: string;
            /** Replay Document Id */
            replay_document_id?: number | null;
            /** Series Id */
            series_id: string;
        };
        /** GroupConstraint */
        GroupConstraint: {
            /**
             * Max Weight
             * @default 1
             */
            max_weight?: number;
            /** Members */
            members: string[];
            /**
             * Min Weight
             * @default 0
             */
            min_weight?: number;
            /** Name */
            name: string;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** IdentityCandidate */
        IdentityCandidate: {
            /** Composite Figi */
            composite_figi?: string | null;
            /** Exchange Code */
            exchange_code?: string | null;
            /** Figi */
            figi: string;
            /** Market Sector */
            market_sector?: string | null;
            /** Name */
            name?: string | null;
            /** Security Type */
            security_type?: string | null;
            /** Share Class Figi */
            share_class_figi?: string | null;
            /** Ticker */
            ticker?: string | null;
        };
        /** IdentityHistoryRecord */
        IdentityHistoryRecord: {
            /**
             * Announced Effective
             * @description The source explicitly announced the future start date
             * @default false
             */
            announced_effective?: boolean;
            /** Basis */
            basis: string;
            /** Fact Id */
            fact_id: string;
            /** Issuer Id */
            issuer_id: string;
            /** Issuer Name */
            issuer_name: string;
            /** Listing Id */
            listing_id: string;
            /** Mic */
            mic: string | null;
            /**
             * Observed On
             * Format: date
             */
            observed_on: string;
            /** Security Id */
            security_id: string;
            /** Share Class */
            share_class: string;
            /** Source Title */
            source_title: string;
            /** Source Url */
            source_url: string;
            /**
             * Status
             * @enum {string}
             */
            status: "listed" | "quoted" | "delisted";
            /** Ticker */
            ticker: string;
            /**
             * Valid From
             * Format: date
             */
            valid_from: string;
            /**
             * Valid Until
             * @description Exclusive end of this assertion
             */
            valid_until?: string | null;
        };
        /** IdentityHistoryResult */
        IdentityHistoryResult: {
            /** Candidates */
            candidates: components["schemas"]["IdentityHistoryRecord"][];
            /** Coverage Note */
            coverage_note: string;
            /**
             * Date Basis
             * @enum {string}
             */
            date_basis: "historical" | "prospective";
            /**
             * Effective On
             * Format: date
             */
            effective_on: string;
            /** Identifier */
            identifier: string;
            /**
             * Identifier Type
             * @enum {string}
             */
            identifier_type: "ticker" | "issuer_id" | "security_id" | "listing_id";
            /** Inactive Candidates */
            inactive_candidates: components["schemas"]["IdentityHistoryRecord"][];
            /**
             * Known On
             * Format: date
             */
            known_on: string;
            /** Mic */
            mic: string | null;
            /** Previous Versions */
            previous_versions: components["schemas"]["IdentityHistoryRecord"][];
            /**
             * Resolution
             * @enum {string}
             */
            resolution: "resolved" | "ambiguous" | "delisted" | "unresolved";
            /**
             * Reviewed On
             * Format: date
             */
            reviewed_on: string;
            /** Version */
            version: string;
        };
        /** IdentityMappingRequest */
        IdentityMappingRequest: {
            /** Exchange Code */
            exchange_code?: string | null;
            /**
             * Id Type
             * @enum {string}
             */
            id_type: "TICKER" | "ID_ISIN" | "ID_CUSIP" | "ID_SEDOL" | "ID_BB_GLOBAL";
            /** Id Value */
            id_value: string;
            /**
             * Include Unlisted Equities
             * @default false
             */
            include_unlisted_equities?: boolean;
            /** Mic Code */
            mic_code?: string | null;
        };
        /** IdentityMappingResult */
        IdentityMappingResult: {
            /** Candidates */
            candidates: components["schemas"]["IdentityCandidate"][];
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /**
             * Resolution
             * @enum {string}
             */
            resolution: "candidate" | "ambiguous" | "unresolved";
            /** Warnings */
            warnings?: string[];
        };
        /** IndiaFilingsRequest */
        IndiaFilingsRequest: {
            /**
             * Exchange
             * @enum {string}
             */
            exchange: "NSE" | "BSE";
            /** Records */
            records: {
                [key: string]: unknown;
            }[];
        };
        /** MarketDataRequest */
        MarketDataRequest: {
            /** Currency */
            currency?: string | null;
            /** Exchange */
            exchange?: string | null;
            /** Market */
            market: string;
            /** Ticker */
            ticker: string;
        };
        /** MarketEvidenceRead */
        MarketEvidenceRead: {
            /** Actions */
            actions: components["schemas"]["ReviewedMarketAction"][];
            /**
             * Coverage
             * @enum {string}
             */
            coverage: "reviewed_events" | "no_reviewed_events";
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Interruptions */
            interruptions: components["schemas"]["MarketInterruption"][];
            /**
             * Known On
             * Format: date
             */
            known_on: string;
            /** Mic */
            mic: string;
            /** Notes */
            notes: string[];
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /** Ticker */
            ticker: string;
        };
        /** MarketEvidenceSource */
        MarketEvidenceSource: {
            /**
             * Public On
             * Format: date
             */
            public_on: string;
            /** Title */
            title: string;
            /** Url */
            url: string;
        };
        /** MarketHistoryResult */
        MarketHistoryResult: {
            /**
             * Adjustment State
             * @default unknown
             * @enum {string}
             */
            adjustment_state?: "adjusted" | "unadjusted" | "not_applicable" | "unknown";
            /** Close Price */
            close_price: string;
            /** Currency */
            currency: string;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Exchange */
            exchange?: string | null;
            /** Market */
            market: string;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at?: string;
            /**
             * Price Type
             * @default end_of_day
             * @enum {string}
             */
            price_type?: "real_time" | "delayed" | "end_of_day" | "unknown" | "manual";
            /** Provider Name */
            provider_name: string;
            /** Provider Symbol */
            provider_symbol: string;
            /** Ticker */
            ticker: string;
            /** Warnings */
            warnings?: string[];
        };
        /** MarketInterruption */
        MarketInterruption: {
            /** Affected Scope */
            affected_scope: string;
            /**
             * All Symbols Halted By
             * Format: date-time
             */
            all_symbols_halted_by: string;
            /** Exception Note */
            exception_note: string;
            /**
             * General Resumption At
             * Format: date-time
             */
            general_resumption_at: string;
            /** Mic */
            mic: string;
            /**
             * Quote Feed Loss At
             * Format: date-time
             */
            quote_feed_loss_at: string;
            /**
             * Session Date
             * Format: date
             */
            session_date: string;
            /** Sources */
            sources: components["schemas"]["MarketEvidenceSource"][];
        };
        /** MarketQuoteResult */
        MarketQuoteResult: {
            /**
             * Adjustment State
             * @default not_applicable
             * @enum {string}
             */
            adjustment_state?: "adjusted" | "unadjusted" | "not_applicable" | "unknown";
            /** Change Percent */
            change_percent?: string | null;
            /** Currency */
            currency: string;
            /** Current Price */
            current_price: string;
            /** Delay Minutes */
            delay_minutes?: number | null;
            /** Exchange */
            exchange?: string | null;
            /** Fifty Two Week High */
            fifty_two_week_high?: string | null;
            /** Fifty Two Week Low */
            fifty_two_week_low?: string | null;
            /** Market */
            market: string;
            /** Market Cap */
            market_cap?: string | null;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at?: string;
            /** Pe Ratio */
            pe_ratio?: string | null;
            /**
             * Price Type
             * @default unknown
             * @enum {string}
             */
            price_type?: "real_time" | "delayed" | "end_of_day" | "unknown" | "manual";
            /** Provider Name */
            provider_name: string;
            /** Provider Symbol */
            provider_symbol: string;
            /**
             * Source Date
             * @description Trading date explicitly supplied by the provider.
             */
            source_date?: string | null;
            /** Source Timestamp */
            source_timestamp?: string | null;
            /** Ticker */
            ticker: string;
            /** Volume */
            volume?: number | null;
            /** Warnings */
            warnings?: string[];
        };
        /** OpeningResearchAsset */
        OpeningResearchAsset: {
            /** Company Id */
            company_id?: number | null;
            /** Currency */
            currency: string;
            /** Key */
            key: string;
            /** Mic */
            mic?: string | null;
            /** Quantity */
            quantity: string;
            /** Ticker */
            ticker: string;
            /** Value Base */
            value_base?: string | null;
            /** Weight */
            weight?: number | null;
        };
        /** PassageHit */
        PassageHit: {
            /** Company Id */
            company_id: number | null;
            /** End Char */
            end_char: number;
            /** Href */
            href: string;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Original End Char */
            original_end_char: number;
            /** Original Span Sha256 */
            original_span_sha256: string;
            /** Original Start Char */
            original_start_char: number;
            /** Page */
            page: number | null;
            /** Passage Id */
            passage_id: string;
            /** Published At */
            published_at: string | null;
            /** Quote */
            quote: string;
            /** Rank */
            rank?: number | null;
            /** Record Id */
            record_id: number;
            /**
             * Scope
             * @enum {string}
             */
            scope: "shared" | "private";
            /** Source Date */
            source_date: string | null;
            /** Source Href */
            source_href: string;
            /**
             * Source Kind
             * @enum {string}
             */
            source_kind: "document" | "brief_source";
            /** Source Text Sha256 */
            source_text_sha256: string;
            /** Source Url */
            source_url: string | null;
            /** Source Version */
            source_version: string;
            /** Start Char */
            start_char: number;
            /**
             * Text Basis
             * @enum {string}
             */
            text_basis: "stored_text" | "html_visible_text_v1";
            /** Text Sha256 */
            text_sha256: string;
            /** Title */
            title: string;
        };
        /** PassageSearchRead */
        PassageSearchRead: {
            /** Ranking Method */
            ranking_method: string;
            /** Results */
            results: components["schemas"]["PassageHit"][];
        };
        /** PeerDiscoveryRequest */
        PeerDiscoveryRequest: {
            /** Country */
            country?: string | null;
            /** Industry */
            industry?: string | null;
            /**
             * Limit
             * @default 50
             */
            limit?: number;
            /** Query */
            query?: string | null;
            /** Sector */
            sector?: string | null;
        };
        /** PortfolioAssetBounds */
        PortfolioAssetBounds: {
            /**
             * Max Weight
             * @default 1
             */
            max_weight?: number;
            /**
             * Min Weight
             * @default 0
             */
            min_weight?: number;
        };
        /** PortfolioHistoryRunRequest */
        PortfolioHistoryRunRequest: {
            /**
             * Allow Retrospective Opening
             * @default false
             */
            allow_retrospective_opening?: boolean;
            /** Asset Bounds */
            asset_bounds?: {
                [key: string]: components["schemas"]["PortfolioAssetBounds"];
            };
            /** Decision Date */
            decision_date?: string | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Expected Dataset Sha256 */
            expected_dataset_sha256: string;
            /**
             * Known At
             * Format: date-time
             */
            known_at: string;
            /**
             * Operation
             * @enum {string}
             */
            operation: "allocation" | "simulation" | "report";
            /** Rebalance */
            rebalance?: ("monthly" | "quarterly" | "yearly" | "each_period") | null;
            /**
             * Request Key
             * Format: uuid
             */
            request_key: string;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /** Strategy */
            strategy?: ("buy_and_hold" | "constant_weight") | null;
            /** Transaction Cost Bps */
            transaction_cost_bps?: number | null;
            /** Weight Basis */
            weight_basis?: ("equal_weight" | "opening_weights") | null;
        };
        /** PortfolioResearchInputs */
        PortfolioResearchInputs: {
            /** Base Currency */
            base_currency: string;
            /** Benchmark Returns */
            benchmark_returns?: components["schemas"]["ReportObservation"][] | null;
            dataset?: components["schemas"]["ResearchDataset"] | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Exclusions */
            exclusions?: string[];
            /** Fx Sources */
            fx_sources?: components["schemas"]["ResearchFxSource"][];
            /**
             * Input Sha256
             * @default
             */
            input_sha256?: string;
            /** Intervals */
            intervals?: components["schemas"]["PortfolioResearchInterval"][];
            /**
             * Known At
             * Format: date-time
             */
            known_at: string;
            /** Notes */
            notes?: string[];
            /**
             * Origin
             * @enum {string}
             */
            origin: "sample" | "owned";
            /** Portfolio Id */
            portfolio_id: number;
            /** Price Sources */
            price_sources?: components["schemas"]["ResearchPriceSource"][];
            /** Report Returns */
            report_returns?: components["schemas"]["ReportObservation"][] | null;
            /** Source Transaction Ids */
            source_transaction_ids?: number[];
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /**
             * Status
             * @enum {string}
             */
            status: "complete" | "partial" | "unavailable";
            /** Windows */
            windows?: components["schemas"]["PortfolioResearchWindow"][];
        };
        /** PortfolioResearchInterval */
        PortfolioResearchInterval: {
            /** Asset Returns */
            asset_returns: {
                [key: string]: number;
            } | null;
            /** Benchmark Config Id */
            benchmark_config_id?: number | null;
            /** Benchmark Return */
            benchmark_return: number | null;
            /** Closing Activity Count */
            closing_activity_count: number;
            /** Closing Cash Base */
            closing_cash_base: string | null;
            /** Dividends Base */
            dividends_base: string | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** End Nav */
            end_nav: string | null;
            /** Exclusions */
            exclusions: string[];
            /** Fees Base */
            fees_base: string | null;
            /** Interval Transaction Ids */
            interval_transaction_ids: number[];
            /**
             * Knowledge Basis
             * @enum {string}
             */
            knowledge_basis: "as_recorded" | "retrospective";
            /**
             * Membership Basis
             * @enum {string}
             */
            membership_basis: "reconciled_opening_snapshot" | "recorded_activity_only";
            /**
             * Nav Basis
             * @enum {string}
             */
            nav_basis: "reconciled_snapshots" | "unavailable";
            /** Net External Flow */
            net_external_flow: string | null;
            /** Opening Activity Count */
            opening_activity_count: number;
            /** Opening Assets */
            opening_assets: components["schemas"]["OpeningResearchAsset"][];
            /** Opening Cash Base */
            opening_cash_base: string | null;
            /** Opening Known At */
            opening_known_at: string | null;
            /** Portfolio Return */
            portfolio_return: number | null;
            /** Source Fx Observation Ids */
            source_fx_observation_ids: number[];
            /** Source Market Price Ids */
            source_market_price_ids: number[];
            /** Source Snapshot Ids */
            source_snapshot_ids: number[];
            /** Source Transaction Ids */
            source_transaction_ids: number[];
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /** Start Nav */
            start_nav: string | null;
            /** Taxes Base */
            taxes_base: string | null;
        };
        /** PortfolioResearchWindow */
        PortfolioResearchWindow: {
            dataset: components["schemas"]["ResearchDataset"];
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /**
             * Knowledge Basis
             * @enum {string}
             */
            knowledge_basis: "as_recorded" | "retrospective";
            /**
             * Opening Known At
             * Format: date-time
             */
            opening_known_at: string;
            /** Opening Weights */
            opening_weights: {
                [key: string]: number;
            };
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
        };
        /** ReportObservation */
        ReportObservation: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Return Decimal */
            return_decimal: number;
        };
        /** ReportRequest */
        ReportRequest: {
            /** Benchmark */
            benchmark?: components["schemas"]["ReportObservation"][] | null;
            /**
             * Periods Per Year
             * @default 252
             */
            periods_per_year?: number;
            /** Returns */
            returns: components["schemas"]["ReportObservation"][];
            /**
             * Risk Free Rate
             * @default 0.04
             */
            risk_free_rate?: number;
            /** Source Label */
            source_label: string;
            /**
             * Title
             * @default Research return report
             */
            title?: string;
        };
        /** ResearchAsset */
        ResearchAsset: {
            /** Currency */
            currency: string;
            /** Key */
            key: string;
            /** Ticker */
            ticker: string;
        };
        /** ResearchCapabilities */
        ResearchCapabilities: {
            /** Adapters */
            adapters: components["schemas"]["AdapterCapability"][];
            /** Limits */
            limits: {
                [key: string]: number;
            };
            /** Warnings */
            warnings?: string[];
        };
        /** ResearchDataset */
        ResearchDataset: {
            /** Assets */
            assets: components["schemas"]["ResearchAsset"][];
            /** Base Currency */
            base_currency: string;
            /** Observations */
            observations: components["schemas"]["ReturnObservation"][];
            /**
             * Periods Per Year
             * @default 252
             */
            periods_per_year?: number;
            /**
             * Return Basis
             * @enum {string}
             */
            return_basis: "price_return" | "total_return";
            /** Source Label */
            source_label: string;
        };
        /** ResearchFxSource */
        ResearchFxSource: {
            /** Base Currency */
            base_currency: string;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Id */
            id: number;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Provider */
            provider: string;
            /** Quote Currency */
            quote_currency: string;
            /** Rate */
            rate: string;
            /**
             * Source Timestamp
             * Format: date-time
             */
            source_timestamp: string;
            /** Source Url */
            source_url: string | null;
        };
        /** ResearchListArchive */
        ResearchListArchive: {
            /** Archived */
            archived: boolean;
            /** Expected Version */
            expected_version: number;
        };
        /** ResearchListInput */
        ResearchListInput: {
            /** Company Ids */
            company_ids: number[];
            /** Name */
            name: string;
        };
        /** ResearchListMemberRead */
        ResearchListMemberRead: {
            /** Company Id */
            company_id: number;
            /** Market */
            market: string;
            /** Name */
            name: string;
            /** Position */
            position: number;
            /** Ticker */
            ticker: string;
        };
        /** ResearchListPage */
        ResearchListPage: {
            /** Items */
            items: components["schemas"]["ResearchListRead"][];
            /** Limit */
            limit: number;
            /** Offset */
            offset: number;
            /** Total */
            total: number;
        };
        /** ResearchListRead */
        ResearchListRead: {
            /** Archived */
            archived: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Id */
            id: number;
            /** Members */
            members: components["schemas"]["ResearchListMemberRead"][];
            /** Name */
            name: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Version */
            version: number;
        };
        /** ResearchListReplace */
        ResearchListReplace: {
            /** Company Ids */
            company_ids: number[];
            /** Expected Version */
            expected_version: number;
            /** Name */
            name: string;
        };
        /** ResearchPresetRead */
        ResearchPresetRead: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Id */
            id: number;
            /** Input Sha256 */
            input_sha256: string;
            /** Kind */
            kind: string;
            /** Name */
            name: string;
            /** Output Sha256 */
            output_sha256: string;
            /** Source Run Id */
            source_run_id: number;
            /** Version */
            version: number;
        };
        /** ResearchPresetReplayRequest */
        ResearchPresetReplayRequest: {
            /** Input Sha256 */
            input_sha256: string;
            /** Request Key */
            request_key?: string | null;
        };
        /** ResearchPresetSave */
        ResearchPresetSave: {
            /**
             * Expected Version
             * @default 0
             */
            expected_version?: number;
            /** Input Sha256 */
            input_sha256: string;
            /** Name */
            name: string;
            /** Run Id */
            run_id: number;
        };
        /** ResearchPriceSource */
        ResearchPriceSource: {
            /** Adjustment State */
            adjustment_state: string;
            /** Company Id */
            company_id: number;
            /** Currency */
            currency: string;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Id */
            id: number;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Price */
            price: string;
            /** Price Type */
            price_type: string;
            /** Provider */
            provider: string;
            /** Provider Symbol */
            provider_symbol: string | null;
            /**
             * Source Timestamp
             * Format: date-time
             */
            source_timestamp: string;
            /** Source Url */
            source_url: string | null;
            /** Ticker */
            ticker: string;
        };
        /** ResearchReplayEvidence */
        ResearchReplayEvidence: {
            /** Changes */
            changes: components["schemas"]["ResearchVersionChange"][];
            /** Output Matches */
            output_matches: boolean;
            /** Preset Id */
            preset_id: number;
            /** Preset Name */
            preset_name: string;
            /** Preset Version */
            preset_version: number;
            /** Source Output Sha256 */
            source_output_sha256: string;
            /** Source Run Id */
            source_run_id: number;
        };
        /** ResearchRunManifest */
        ResearchRunManifest: {
            /** Adapter */
            adapter: string;
            /** Adapter Version */
            adapter_version: string;
            /** Application Observed Cutoff */
            application_observed_cutoff?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Dependencies */
            dependencies: {
                [key: string]: string;
            };
            /**
             * Deterministic Seed
             * @default 0
             */
            deterministic_seed?: number;
            /** Input Sha256 */
            input_sha256: string;
            /**
             * Knowledge Policy
             * @enum {string}
             */
            knowledge_policy: "unverified_research" | "reference_snapshot" | "portfolio_history_cutoff";
            /** Output Sha256 */
            output_sha256: string;
            /** Public Information Cutoff */
            public_information_cutoff?: string | null;
            /**
             * Schema Version
             * @default research-lab/v1
             * @constant
             */
            schema_version?: "research-lab/v1";
            /**
             * Snapshot Created At
             * Format: date-time
             */
            snapshot_created_at: string;
            /**
             * Source Assertion
             * @enum {string}
             */
            source_assertion: "user_supplied_unverified" | "pinned_reference_snapshot" | "owned_portfolio_history";
            /** Valuation As Of */
            valuation_as_of?: string | null;
        };
        /** ResearchRunResult */
        ResearchRunResult: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "allocation" | "simulation" | "report" | "peers";
            manifest: components["schemas"]["ResearchRunManifest"];
            /** Receipt Sha256 */
            receipt_sha256?: string | null;
            replay?: components["schemas"]["ResearchReplayEvidence"] | null;
            /** Result */
            result: {
                [key: string]: unknown;
            };
            /** Run Id */
            run_id: number;
            /**
             * Status
             * @default complete
             * @constant
             */
            status?: "complete";
            /** Warnings */
            warnings?: string[];
        };
        /** ResearchRunSummary */
        ResearchRunSummary: {
            /** Adapter */
            adapter?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Input Sha256 */
            input_sha256?: string | null;
            /** Kind */
            kind: string;
            /** Run Id */
            run_id: number;
            /** Status */
            status: string;
        };
        /** ResearchVersionChange */
        ResearchVersionChange: {
            /** After */
            after: string | null;
            /** Before */
            before: string | null;
            /** Component */
            component: string;
        };
        /** ReturnObservation */
        ReturnObservation: {
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Returns */
            returns: {
                [key: string]: number;
            };
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
        };
        /** ReviewedMarketAction */
        ReviewedMarketAction: {
            /**
             * Action Type
             * @enum {string}
             */
            action_type: "split" | "dividend";
            /**
             * Announcement Date
             * Format: date
             */
            announcement_date: string;
            /** Cash Amount */
            cash_amount?: string | null;
            /** Currency */
            currency?: string | null;
            /** Distribution Date */
            distribution_date?: string | null;
            /** Effective Date */
            effective_date?: string | null;
            /** Ex Date */
            ex_date?: string | null;
            /** Issuer Id */
            issuer_id: string;
            /** Listing Id */
            listing_id: string;
            /** Mic */
            mic: string;
            /** New Shares */
            new_shares?: number | null;
            /** Old Shares */
            old_shares?: number | null;
            /** Payment Date */
            payment_date?: string | null;
            /** Per Share Basis */
            per_share_basis: string;
            /** Prior Price Multiplier */
            prior_price_multiplier?: string | null;
            /**
             * Public On
             * Format: date
             */
            public_on: string;
            /**
             * Record Date
             * Format: date
             */
            record_date: string;
            /** Security Id */
            security_id: string;
            /** Sources */
            sources: components["schemas"]["MarketEvidenceSource"][];
            /** Split Trading Date */
            split_trading_date?: string | null;
            /**
             * Status
             * @default announced
             * @enum {string}
             */
            status?: "announced" | "issuer_confirmed";
            /** Ticker */
            ticker: string;
        };
        /** SecFactsAdapterRequest */
        SecFactsAdapterRequest: {
            /** As Of */
            as_of?: string | null;
            filing_period?: components["schemas"]["SecFilingPeriod"] | null;
            /**
             * Max Years
             * @default 5
             */
            max_years?: number;
        };
        /** SecFilingPeriod */
        SecFilingPeriod: {
            /** Accession */
            accession: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /**
             * Period Type
             * @enum {string}
             */
            period_type: "quarterly" | "ytd" | "transition" | "instant";
            /** Replay Document Id */
            replay_document_id?: number | null;
            /** Start */
            start?: string | null;
        };
        /** SecurityReferenceResult */
        SecurityReferenceResult: {
            /** Active */
            active?: boolean | null;
            /** Cik */
            cik?: string | null;
            /** Composite Figi */
            composite_figi?: string | null;
            /** Currency */
            currency: string;
            /** Exchange */
            exchange: string;
            /** Market */
            market: string;
            /** Name */
            name?: string | null;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Provider */
            provider: string;
            /** Requested Date */
            requested_date?: string | null;
            /** Share Class Figi */
            share_class_figi?: string | null;
            /** Ticker */
            ticker: string;
            /** Warnings */
            warnings?: string[];
        };
        /** SimulationRequest */
        SimulationRequest: {
            dataset: components["schemas"]["ResearchDataset"];
            /**
             * Engine
             * @default native
             * @enum {string}
             */
            engine?: "native" | "bt";
            /** Initial Weights */
            initial_weights: {
                [key: string]: number;
            };
            /**
             * Rebalance
             * @default monthly
             * @enum {string}
             */
            rebalance?: "monthly" | "quarterly" | "yearly" | "each_period";
            /**
             * Strategy
             * @default buy_and_hold
             * @enum {string}
             */
            strategy?: "buy_and_hold" | "constant_weight";
            /**
             * Transaction Cost Bps
             * @default 0
             */
            transaction_cost_bps?: number;
            /**
             * Weight Decision Date
             * Format: date
             */
            weight_decision_date: string;
        };
        /** SourceAdapterCapability */
        SourceAdapterCapability: {
            /** Adapter */
            adapter: string;
            /** Available */
            available: boolean;
            /** Dependency Version */
            dependency_version?: string | null;
            /** Status */
            status: string;
            /** Warnings */
            warnings?: string[];
        };
        /** SourceAdapterResult */
        SourceAdapterResult: {
            /** Adapter */
            adapter: string;
            /** Candidate Ids */
            candidate_ids?: number[];
            /**
             * Created Count
             * @default 0
             */
            created_count?: number;
            /** Details */
            details?: {
                [key: string]: unknown;
            };
            /**
             * Duplicate Count
             * @default 0
             */
            duplicate_count?: number;
            /**
             * Fetched Count
             * @default 0
             */
            fetched_count?: number;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Processing Run Id */
            processing_run_id?: number | null;
            /** Raw Document Ids */
            raw_document_ids?: number[];
            /**
             * Status
             * @default success
             * @enum {string}
             */
            status?: "success" | "partial" | "unavailable";
            /** Warnings */
            warnings?: string[];
        };
        /** SourceJobRead */
        SourceJobRead: {
            /** Attempt Count */
            attempt_count: number;
            /** Checkpoint Document Id */
            checkpoint_document_id: number | null;
            /** Finalization Attempts */
            finalization_attempts: number;
            /** Finished At */
            finished_at: string | null;
            /** Id */
            id: number;
            /** Last Error Code */
            last_error_code: string | null;
            /** Lease Expires At */
            lease_expires_at: string | null;
            /**
             * Max Attempts
             * @default 3
             */
            max_attempts?: number;
            /**
             * Max Finalization Attempts
             * @default 3
             */
            max_finalization_attempts?: number;
            /** Next Attempt At */
            next_attempt_at: string | null;
            /** Processing Run Id */
            processing_run_id: number;
            request: components["schemas"]["IdentityMappingRequest"];
            /** Request Hash */
            request_hash: string;
            result?: components["schemas"]["IdentityMappingResult"] | null;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "retrying" | "succeeded" | "failed" | "cancelled";
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
        };
        /** SourceJobSubmit */
        SourceJobSubmit: {
            /** Idempotency Key */
            idempotency_key: string;
            request: components["schemas"]["IdentityMappingRequest"];
        };
        /** SourceJobSummary */
        SourceJobSummary: {
            /** Attempt Count */
            attempt_count: number;
            /** Checkpoint Document Id */
            checkpoint_document_id: number | null;
            /** Finalization Attempts */
            finalization_attempts: number;
            /** Finished At */
            finished_at: string | null;
            /** Id */
            id: number;
            /** Last Error Code */
            last_error_code: string | null;
            /** Lease Expires At */
            lease_expires_at: string | null;
            /**
             * Max Attempts
             * @default 3
             */
            max_attempts?: number;
            /**
             * Max Finalization Attempts
             * @default 3
             */
            max_finalization_attempts?: number;
            /** Next Attempt At */
            next_attempt_at: string | null;
            /** Processing Run Id */
            processing_run_id: number;
            request: components["schemas"]["IdentityMappingRequest"];
            /** Request Hash */
            request_hash: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "retrying" | "succeeded" | "failed" | "cancelled";
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
        };
        /** SourceWorkerStatus */
        SourceWorkerStatus: {
            /**
             * Checked At
             * Format: date-time
             */
            checked_at: string;
            /** Last Seen At */
            last_seen_at: string | null;
            /** Stale After Seconds */
            stale_after_seconds: number;
            /**
             * Status
             * @enum {string}
             */
            status: "recent" | "stale" | "never_seen";
        };
        /** TranscriptCallRead */
        TranscriptCallRead: {
            /**
             * Call Date
             * Format: date
             */
            call_date: string;
            /** Call Id */
            call_id: string;
            /** Editions */
            editions: components["schemas"]["TranscriptEditionRead"][];
            /** Title */
            title: string;
        };
        /** TranscriptComparisonRead */
        TranscriptComparisonRead: {
            /** Basis */
            basis: string;
            /** Earlier Anchor */
            earlier_anchor: string;
            /** Earlier Call Id */
            earlier_call_id: string;
            /** Earlier Document Id */
            earlier_document_id: number;
            /** Later Anchor */
            later_anchor: string;
            /** Later Call Id */
            later_call_id: string;
            /** Later Document Id */
            later_document_id: number;
            /** Topic */
            topic: string;
        };
        /** TranscriptEditionRead */
        TranscriptEditionRead: {
            /** Accession */
            accession: string;
            /** Document Id */
            document_id: number;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /**
             * Offset Basis
             * @default Character offsets in whitespace-normalized exhibit prose blocks, joined by one newline.
             */
            offset_basis?: string;
            /** Previous Document Id */
            previous_document_id?: number | null;
            /**
             * Published At
             * Format: date-time
             */
            published_at: string;
            /** Removed Anchors */
            removed_anchors?: string[];
            /** Segments */
            segments: components["schemas"]["TranscriptSegmentRead"][];
            /** Source Sha256 */
            source_sha256: string;
            /** Source Url */
            source_url: string;
            /** Version */
            version: number;
        };
        /** TranscriptPoll */
        TranscriptPoll: {
            /**
             * As Of
             * Format: date
             */
            as_of: string;
            /**
             * Overlap Days
             * @default 30
             */
            overlap_days?: number;
            /** Published Before */
            published_before?: string | null;
            /**
             * Replay
             * @default false
             */
            replay?: boolean;
        };
        /** TranscriptRequest */
        TranscriptRequest: {
            /** Exchange */
            exchange?: string | null;
            /** Fiscal Quarter */
            fiscal_quarter: number;
            /** Fiscal Year */
            fiscal_year: number;
            /**
             * Level
             * @default 1
             */
            level?: number;
            /**
             * Provider
             * @enum {string}
             */
            provider: "earningscall" | "fmp";
        };
        /** TranscriptResearchRead */
        TranscriptResearchRead: {
            /** Available */
            available: boolean;
            /** Calls */
            calls: components["schemas"]["TranscriptCallRead"][];
            /** Comparison */
            comparison: components["schemas"]["TranscriptComparisonRead"][];
            /** Coverage */
            coverage: string;
            /** Reviews */
            reviews: components["schemas"]["TranscriptReviewRead"][];
            schedule: components["schemas"]["TranscriptScheduleRead"];
        };
        /** TranscriptReviewInput */
        TranscriptReviewInput: {
            /** Anchor */
            anchor: string;
            /**
             * Classification
             * @enum {string}
             */
            classification: "historical" | "management_guidance" | "aspiration" | "explicit_non_guidance" | "analyst_question" | "unclassified";
            /** Document Id */
            document_id: number;
            /**
             * Expected Version
             * @default 0
             */
            expected_version?: number;
            /**
             * Note
             * @default
             */
            note?: string;
        };
        /** TranscriptReviewRead */
        TranscriptReviewRead: {
            /** Anchor */
            anchor: string;
            /**
             * Classification
             * @enum {string}
             */
            classification: "historical" | "management_guidance" | "aspiration" | "explicit_non_guidance" | "analyst_question" | "unclassified";
            /** Document Id */
            document_id: number;
            /**
             * Expected Version
             * @default 0
             */
            expected_version?: number;
            /** Id */
            id: number;
            /**
             * Note
             * @default
             */
            note?: string;
            /**
             * Numeric Assumption Allowed
             * @default false
             * @constant
             */
            numeric_assumption_allowed?: false;
            /**
             * Reviewed At
             * Format: date-time
             */
            reviewed_at: string;
            /** Version */
            version: number;
        };
        /** TranscriptScheduleInput */
        TranscriptScheduleInput: {
            /** Enabled */
            enabled: boolean;
            /**
             * Overlap Days
             * @default 7
             */
            overlap_days?: number;
        };
        /** TranscriptScheduleRead */
        TranscriptScheduleRead: {
            /** Enabled */
            enabled: boolean;
            /** Last Run Id */
            last_run_id?: number | null;
            /** Next Run At */
            next_run_at?: string | null;
            /**
             * Overlap Days
             * @default 7
             */
            overlap_days?: number;
        };
        /** TranscriptSegmentRead */
        TranscriptSegmentRead: {
            /** Anchor */
            anchor: string;
            /**
             * Change
             * @enum {string}
             */
            change: "original" | "unchanged" | "corrected" | "added";
            /**
             * Classification
             * @enum {string}
             */
            classification: "historical" | "management_guidance" | "aspiration" | "explicit_non_guidance" | "analyst_question" | "unclassified";
            /** End */
            end: number;
            /**
             * Numeric Assumption Allowed
             * @default false
             * @constant
             */
            numeric_assumption_allowed?: false;
            /** Section */
            section: string;
            /** Speaker */
            speaker: string;
            /** Speaker Role */
            speaker_role: string;
            /** Start */
            start: number;
            /** Text */
            text: string;
            /** Topic */
            topic: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    get_financial_period_history_api_companies__company_id__financial_period_history_get: {
        parameters: {
            query?: {
                before_id?: number | null;
                limit?: number;
                public_on?: string | null;
                recorded_as_of?: string | null;
            };
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_FinancialPeriodHistoryPage_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    document_extract_api_companies__company_id__source_adapters_documents__document_id__extract_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
                document_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DocumentExtractionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceAdapterResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    india_filings_api_companies__company_id__source_adapters_india_filings_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IndiaFilingsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceAdapterResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sec_facts_api_companies__company_id__source_adapters_sec_facts_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SecFactsAdapterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceAdapterResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    transcript_api_companies__company_id__source_adapters_transcript_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TranscriptRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceAdapterResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    issuer_transcript_view_api_companies__company_id__source_adapters_transcript_research_get: {
        parameters: {
            query?: {
                published_before?: string | null;
            };
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_TranscriptResearchRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    issuer_transcript_poll_api_companies__company_id__source_adapters_transcript_research_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TranscriptPoll"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceAdapterResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    issuer_transcript_review_api_companies__company_id__source_adapters_transcript_research_reviews_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TranscriptReviewInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_TranscriptReviewRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    issuer_transcript_schedule_api_companies__company_id__source_adapters_transcript_research_schedule_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                company_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TranscriptScheduleInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_TranscriptScheduleRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_actions_api_data_adapters__provider__corporate_actions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: "fmp" | "massive" | "nse_mcp";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AdapterActionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_AdapterActionsResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_dated_quote_api_data_adapters__provider__dated_quote_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: "fmp" | "massive" | "nse_mcp";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AdapterDatedQuoteRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_AdapterDatedQuoteResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_history_api_data_adapters__provider__history_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: "fmp" | "massive" | "nse_mcp";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AdapterHistoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_AdapterHistoryResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_quote_api_data_adapters__provider__quote_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: "fmp" | "massive" | "nse_mcp";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MarketDataRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_MarketQuoteResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_reference_api_data_adapters__provider__reference_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: "fmp" | "massive" | "nse_mcp";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MarketDataRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_SecurityReferenceResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_calendar_api_data_adapters_calendars_schedule_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CalendarScheduleRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_CalendarScheduleResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reviewed_identity_history_api_data_adapters_identity_history_get: {
        parameters: {
            query: {
                effective_on: string;
                identifier: string;
                identifier_type?: "ticker" | "issuer_id" | "security_id" | "listing_id";
                known_on: string;
                mic?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_IdentityHistoryResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adapter_identity_api_data_adapters_identity_openfigi_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IdentityMappingRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_DataAdapterReceipt_IdentityMappingResult__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_source_jobs_api_data_adapters_jobs_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_list_SourceJobSummary__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_source_job_api_data_adapters_jobs__job_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceJobRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_source_job_api_data_adapters_jobs__job_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceJobRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    submit_source_job_api_data_adapters_jobs_openfigi_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SourceJobSubmit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceJobRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_worker_status_api_data_adapters_jobs_worker_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceWorkerStatus_"];
                };
            };
        };
    };
    reviewed_market_evidence_api_data_adapters_market_evidence_get: {
        parameters: {
            query: {
                end_date: string;
                known_on: string;
                mic: string;
                start_date: string;
                ticker: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_MarketEvidenceRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    allocation_api_research_lab_allocation_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AllocationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    research_capabilities_api_research_lab_capabilities_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchCapabilities_"];
                };
            };
        };
    };
    peers_api_research_lab_peers_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PeerDiscoveryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    portfolio_history_run_api_research_lab_portfolio_history__portfolio_id__runs_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                portfolio_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PortfolioHistoryRunRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_presets_api_research_lab_presets_get: {
        parameters: {
            query?: {
                before_id?: number | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_list_ResearchPresetRead__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_preset_api_research_lab_presets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResearchPresetSave"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchPresetRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    replay_preset_api_research_lab_presets__preset_id__replay_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                preset_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResearchPresetReplayRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    report_api_research_lab_report_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReportRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    runs_api_research_lab_runs_get: {
        parameters: {
            query?: {
                before_run_id?: number | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_list_ResearchRunSummary__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_api_research_lab_runs__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_api_research_lab_runs__run_id__export_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    html_report_api_research_lab_runs__run_id__report_html_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    simulation_api_research_lab_simulation_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SimulationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchRunResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_research_lists_api_research_lists_get: {
        parameters: {
            query?: {
                archived?: boolean;
                limit?: number;
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchListPage_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_research_list_api_research_lists_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResearchListInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchListRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_research_list_api_research_lists__list_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchListRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    replace_research_list_api_research_lists__list_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResearchListReplace"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchListRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_research_list_api_research_lists__list_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResearchListArchive"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_ResearchListRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_capabilities_api_source_adapters_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_list_SourceAdapterCapability__"];
                };
            };
        };
    };
    fred_vintage_api_source_adapters_fred_vintage_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FredVintageRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_SourceAdapterResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_published_peer_comparison_api_valuation_relative_saved_models__model_id__published_peers_get: {
        parameters: {
            query: {
                assumption_set_id: number;
            };
            header?: never;
            path: {
                model_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_brief_evaluation_suite_evaluations_ai_brief_source_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_BriefEvaluationBasis_"];
                };
            };
        };
    };
    run_brief_evaluation_evaluations_ai_brief_source_runs_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BriefEvaluationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_EvaluationRunRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    portfolio_research_inputs_portfolios__portfolio_id__research_inputs_get: {
        parameters: {
            query: {
                end_date: string;
                known_at: string;
                start_date: string;
            };
            header?: never;
            path: {
                portfolio_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_PortfolioResearchInputs_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_original_passages_search_evidence_passages_get: {
        parameters: {
            query: {
                company_id?: number | null;
                date_from?: string | null;
                date_to?: string | null;
                known_at?: string | null;
                limit?: number;
                page?: number | null;
                published_before?: string | null;
                q: string;
                record_id?: number | null;
                related?: boolean;
                source_kind?: ("document" | "brief_source") | null;
                source_version?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_PassageSearchRead_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    open_original_passage_search_evidence_passages__passage_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                passage_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiResponse_PassageHit_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
