"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Download, FileSpreadsheet, Layers, RefreshCw, Upload } from "lucide-react";
import { Notice } from "@/components/Notice";
import { downloadFile, uploadFile } from "@/lib/api";

interface ImportResult {
  imported_companies: number;
  imported_contacts: number;
  imported_open_roles: number;
  imported_projects: number;
  already_on_file: { companies: number; contacts: number; open_roles: number; projects: number };
  filled_in: number;
  warnings: string[];
}

function ImportSummary({ result }: { result: ImportResult }) {
  const known = result.already_on_file;
  const rows = [
    { label: "Accounts", added: result.imported_companies, known: known.companies },
    { label: "Contacts (named people)", added: result.imported_contacts, known: known.contacts },
    { label: "Open roles (no name yet)", added: result.imported_open_roles, known: known.open_roles },
    { label: "Projects", added: result.imported_projects, known: known.projects },
  ];
  const added = rows.reduce((total, row) => total + row.added, 0);
  return (
    <div className="p-6 rounded-lg panel-ok space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="font-semibold text-lg text-ink">Import finished</h2>
          <p className="text-sm text-ink-soft">
            {added > 0
              ? `${added} new records were added.`
              : "Everything in this workbook was already on file, so nothing was added twice."}
            {result.filled_in > 0 && ` ${result.filled_in} empty fields on existing records were filled in.`}
          </p>
        </div>
        <Link
          href="/"
          className="px-5 py-2 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-1.5 shrink-0"
        >
          View dashboard <ArrowRight className="w-4 h-4" />
        </Link>
      </div>

      <table className="w-full text-sm text-left bg-surface border border-line rounded-md">
        <thead className="text-muted text-xs">
          <tr className="border-b border-line">
            <th className="py-2.5 px-4 font-semibold">Record</th>
            <th className="py-2.5 px-4 font-semibold text-right">Added</th>
            <th className="py-2.5 px-4 font-semibold text-right">Already on file</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row) => (
            <tr key={row.label}>
              <td className="py-2.5 px-4 text-ink">{row.label}</td>
              <td className="py-2.5 px-4 text-right font-semibold text-ink">{row.added}</td>
              <td className="py-2.5 px-4 text-right text-muted">{row.known}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ExcelStudioPage() {
  const [file, setFile] = useState<File | null>(null);
  const [inspection, setInspection] = useState<any>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [busy, setBusy] = useState<"inspect" | "import" | "export" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const attempt = async (name: "inspect" | "import" | "export", work: () => Promise<void>) => {
    setBusy(name);
    setError(null);
    try {
      await work();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(null);
    }
  };

  const handleInspect = (selected: File) => {
    setFile(selected);
    setInspection(null);
    setImportResult(null);
    attempt("inspect", async () => setInspection(await uploadFile("/excel/inspect", selected)));
  };

  const handleImport = () =>
    attempt("import", async () => {
      setImportResult(await uploadFile("/excel/import", file!));
      setInspection(null);
    });

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">Excel import and export</h1>
          <p className="text-sm text-muted mt-1 max-w-2xl">
            Upload a pursuit workbook to load accounts, contacts and projects. Importing the same workbook again adds only
            what is new, and fills in blanks without overwriting your records.
          </p>
        </div>
        <button
          onClick={() => attempt("export", () => downloadFile("/excel/export", "Marigate_Pursuit_Pipeline.xlsx"))}
          disabled={busy === "export"}
          className="px-5 py-2.5 text-sm font-semibold text-ink bg-surface hover:bg-well border border-line-strong rounded-md transition flex items-center gap-2 shrink-0 disabled:opacity-50"
        >
          <Download className="w-4 h-4" /> {busy === "export" ? "Exporting..." : "Export pipeline"}
        </button>
      </div>

      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}

      <div className="p-10 rounded-lg text-center bg-surface border-2 border-dashed border-line-strong space-y-5">
        <FileSpreadsheet className="w-10 h-10 mx-auto text-accent" />
        <div>
          <h2 className="font-semibold text-lg text-ink">Choose a workbook</h2>
          <p className="text-sm text-muted max-w-lg mx-auto mt-1">
            An .xlsx file with any of these sheets: Master Pipeline, Named Contacts, Active Projects, Outreach Tracker,
            Role Coverage, Pursuit Profiles.
          </p>
        </div>
        <label className="inline-flex items-center gap-2 px-6 py-3 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md cursor-pointer transition focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent">
          <Upload className="w-4 h-4" /> Select file
          <input
            type="file"
            accept=".xlsx"
            className="sr-only"
            onChange={(e) => {
              if (e.target.files?.[0]) handleInspect(e.target.files[0]);
              e.target.value = ""; // so the same file can be chosen again
            }}
          />
        </label>
        {file && (
          <p className="text-sm text-muted">
            <span className="font-semibold text-ink">{file.name}</span> ({(file.size / 1024).toFixed(1)} KB)
            {busy === "inspect" && ", reading..."}
          </p>
        )}
      </div>

      {inspection && (
        <div className="p-6 rounded-lg panel space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-line pb-4">
            <div>
              <h2 className="font-semibold text-lg text-ink">Sheets found</h2>
              <p className="text-sm text-muted">Nothing has been saved yet. Check the sheets, then import.</p>
            </div>
            <button
              onClick={handleImport}
              disabled={busy === "import"}
              className="px-6 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition disabled:opacity-50 shrink-0 flex items-center gap-2"
            >
              {busy === "import" && <RefreshCw className="w-4 h-4 animate-spin" />}
              {busy === "import" ? "Importing..." : "Import workbook"}
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(inspection.parsed_summary || {}).map(([sheetName, sheet]: [string, any]) => (
              <div key={sheetName} className="p-4 rounded-md bg-well border border-line space-y-1.5 min-w-0">
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="font-semibold text-ink flex items-center gap-2">
                    <Layers className="w-4 h-4 text-accent" /> {sheetName}
                  </span>
                  <span className="text-muted">{sheet.row_count} rows</span>
                </div>
                <p className="text-xs text-muted truncate" title={(sheet.columns || []).join(", ")}>
                  {(sheet.columns || []).join(", ")}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {importResult && <ImportSummary result={importResult} />}

      {importResult && importResult.warnings.length > 0 && (
        <div className="p-6 rounded-lg panel-human space-y-3">
          <h2 className="font-semibold text-base text-ink">Needs a look ({importResult.warnings.length})</h2>
          <ul className="list-disc pl-5 space-y-1 text-sm text-ink-soft">
            {importResult.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
