import {fetchApi} from "./transport.ts";
import type {DocumentAsset,RawDocument} from "./documents.ts";

export const listCompanyFilings = (companyId:number) =>
  fetchApi<RawDocument[]>(`/api/companies/${companyId}/filings`);

export const getDocumentAsset = (documentId:number) =>
  fetchApi<DocumentAsset>(`/api/raw-documents/${documentId}/asset`);
