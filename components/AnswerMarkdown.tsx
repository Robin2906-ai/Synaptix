import type { ReactNode } from "react";
import type { SourceArticle } from "../lib/api";

/** Small, deliberately limited Markdown renderer; never injects raw HTML. */
function inline(text: string, sources: SourceArticle[], onSource: (s: SourceArticle) => void): ReactNode[] {
  return text.split(/(\[Article\s+\d+\]|\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/gi).map((part, i) => {
    const citation = /^\[Article\s+(\d+)\]$/i.exec(part);
    if (citation) {
      const source = sources.find((s) => s.number === Number(citation[1]));
      if (source) return <button key={i} type="button" className="citation-button" onClick={() => onSource(source)} aria-label={`Preview source ${source.number}: ${source.title}`}>[{source.number}]</button>;
    }
    if (/^\*\*[^*]+\*\*$/.test(part)) return <b key={i}>{part.slice(2, -2)}</b>;
    if (/^`[^`]+`$/.test(part)) return <code key={i}>{part.slice(1, -1)}</code>;
    if (/^\*[^*]+\*$/.test(part)) return <em key={i}>{part.slice(1, -1)}</em>;
    return part;
  });
}

function cells(line: string) {
  return line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
}

export default function AnswerMarkdown({ text, sources = [], onSource }: {
  text: string;
  sources?: SourceArticle[];
  onSource: (source: SourceArticle) => void;
}) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();
    const key = i;
    if (!line) { i++; continue; }

    if (line.startsWith("```")) {
      const body: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) body.push(lines[i++]);
      if (i < lines.length) i++;
      blocks.push(<pre key={key}><code>{body.join("\n")}</code></pre>);
      continue;
    }

    const heading = /^(#{1,6})\s+(.+)$/.exec(line);
    if (heading) {
      blocks.push(heading[1].length <= 2
        ? <h3 key={key}>{inline(heading[2], sources, onSource)}</h3>
        : <h4 key={key}>{inline(heading[2], sources, onSource)}</h4>);
      i++; continue;
    }

    if (line.includes("|") && i + 1 < lines.length &&
        cells(lines[i + 1]).every((cell) => /^:?-{3,}:?$/.test(cell))) {
      const headers = cells(line);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) rows.push(cells(lines[i++]));
      blocks.push(<div key={key} className="answer-table-wrap"><table>
        <thead><tr>{headers.map((value, j) => <th key={j}>{inline(value, sources, onSource)}</th>)}</tr></thead>
        <tbody>{rows.map((row, j) => <tr key={j}>{headers.map((_, k) => <td key={k}>{inline(row[k] ?? "", sources, onSource)}</td>)}</tr>)}</tbody>
      </table></div>);
      continue;
    }

    const listPattern = /^(?:[-*+]\s+|\d+\.\s+)/;
    if (listPattern.test(line)) {
      const ordered = /^\d+\./.test(line);
      const items: string[] = [];
      while (i < lines.length && listPattern.test(lines[i].trim()) &&
          /^\d+\./.test(lines[i].trim()) === ordered) {
        items.push(lines[i++].trim().replace(listPattern, ""));
      }
      const children = items.map((item, j) => <li key={j}>{inline(item, sources, onSource)}</li>);
      blocks.push(ordered ? <ol key={key}>{children}</ol> : <ul key={key}>{children}</ul>);
      continue;
    }

    const para = [line];
    i++;
    while (i < lines.length && lines[i].trim() && !/^(?:#{1,6}\s|```|[-*+]\s|\d+\.\s)/.test(lines[i].trim())) {
      if (lines[i].includes("|") && i + 1 < lines.length && cells(lines[i + 1]).every((c) => /^:?-{3,}:?$/.test(c))) break;
      para.push(lines[i++].trim());
    }
    blocks.push(<p key={key}>{inline(para.join("\n"), sources, onSource)}</p>);
  }
  return <div className="answer-markdown">{blocks}</div>;
}
