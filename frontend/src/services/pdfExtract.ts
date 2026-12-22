import type { OCRExtractedMedication } from '../types/patient';

// Matches a prescription table row, e.g. "Paracetamol 500 mg 1 tablet Twice daily 3 days".
const ROW =
  /^(.+?)\s+(\d[\d,.]*\s?(?:mg|mcg|g|ml|IU))\s+(\d+\s+(?:tablet|capsule|sachet|puff|drop|ml|inhalation)s?)\s+(.+?)\s+(\d+\s+(?:day|week|month)s?)$/i;

export function parseMedicines(lines: string[]): OCRExtractedMedication[] {
  return lines.flatMap((line, i) => {
    const m = line.trim().match(ROW);
    if (!m) return [];
    const [, medicineName, strength, dosage, frequency, duration] = m;
    // confidence 0 means "no score": this is text reading, not a scored OCR model.
    return [{ id: `med_${Date.now()}_${i}`, medicineName, strength, dosage, frequency, duration, confidence: 0, status: 'pending' as const }];
  });
}

/** Reads the text layer of a PDF in the browser. Scans and photos have no text layer. */
export async function readPdfLines(file: File): Promise<string[]> {
  const pdfjs = await import('pdfjs-dist');
  const worker = await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
  pdfjs.GlobalWorkerOptions.workerSrc = worker.default;

  const pdf = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
  const lines: string[] = [];
  for (let n = 1; n <= pdf.numPages; n++) {
    const { items } = await (await pdf.getPage(n)).getTextContent();
    // Group text pieces that share a height into one line, ordered left to right.
    const rows = new Map<number, { x: number; text: string }[]>();
    for (const item of items) {
      if (!('str' in item) || !item.str.trim()) continue;
      const y = Math.round(item.transform[5] / 3);
      rows.set(y, [...(rows.get(y) ?? []), { x: item.transform[4], text: item.str.trim() }]);
    }
    [...rows.entries()]
      .sort((a, b) => b[0] - a[0])
      .forEach(([, row]) => lines.push(row.sort((a, b) => a.x - b.x).map((p) => p.text).join(' ')));
  }
  return lines;
}
