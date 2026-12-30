import { memo, useEffect, useRef, type ReactNode } from "react";
import type { SourceArticle } from "../lib/api";
import { singleCitations } from "../lib/citations";

// Load math only for answers that contain it. React never interprets model HTML.
const Equation = memo(function Equation({tex, display}: {tex: string; display: boolean}) {
  const target = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const node = target.current;
    if (!node) return;
    let active = true;
    const fallback = () => { if (active) node.textContent = tex; };
    if (tex.length > 4096) { fallback(); return; }
    void import("katex").then(({default: katex}) => {
      if (!active) return;
      katex.render(tex, node, {
        displayMode: display, trust: false, throwOnError: true, strict: "error",
        maxExpand: 500, maxSize: 12, output: "htmlAndMathml",
      });
    }).catch(fallback);
    return () => { active = false; node.replaceChildren(); };
  }, [tex, display]);
  return <span ref={target} className={display ? "answer-equation block-math" : "answer-equation"} />;
});

// Match code and complete formulas before processing Markdown within the prose.
// Single dollar delimiters require non-space edges so "$5 and $10" stays literal.
const token = /(`[^`]+`|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]|\$\$[\s\S]*?\$\$|(?<![\\$])\$(?![\s$])(?:\\.|[^$\\\n])+(?<!\s)\$(?![\d$])|\[Article\s+\d+\]|\*\*[^*]+\*\*|\*[^*]+\*)/gi;

function inline(text: string, sources: SourceArticle[], onSource: (s: SourceArticle) => void): ReactNode[] {
  return text.split(token).map((part, i) => {
    if (i % 2 === 0) return part;
    if (part.startsWith("\\") || part.startsWith("$")) {
      const display = part.startsWith("\\[") || part.startsWith("$$");
      const edge = !display && part.startsWith("$") ? 1 : 2;
      return <Equation key={i} tex={part.slice(edge, -edge).trim()} display={display} />;
    }
    const citation = /^\[Article\s+(\d+)\]$/i.exec(part);
    if (citation) {
      const source = sources.find((s) => s.number === Number(citation[1]));
      if (source) return <button key={i} type="button" className="citation-button" onClick={() => onSource(source)} aria-label={`Preview source ${source.number}: ${source.title}`}>[{source.number}]</button>;
    }
    if (/^\*\*[^*]+\*\*$/.test(part)) return <b key={i}>{inline(part.slice(2, -2), sources, onSource)}</b>;
    if (/^`[^`]+`$/.test(part)) return <code key={i}>{part.slice(1, -1)}</code>;
    if (/^\*[^*]+\*$/.test(part)) return <em key={i}>{inline(part.slice(1, -1), sources, onSource)}</em>;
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
  // Citations open the source preview, so a link the model adds after one is noise.
  const lines = singleCitations(text).replace(/(\[Article\s+\d+\])\(https?:(?:[^\s()]|\([^\s()]*\))*\)?/gi, "$1").replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  /** A short first line is the answer itself, once it is complete. */
  const isLead = (paragraph: string) => {
    const plain = paragraph.replace(/\[Article\s+\d+\]|[*`]/gi, "").trim();
    return !blocks.length && plain.length <= 64 && !plain.endsWith(":") && !/[\\$]/.test(plain) && (i < lines.length || sources.length > 0);
  };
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
    blocks.push(<p key={key} className={isLead(para.join(" ")) ? "answer-lead" : undefined}>{inline(para.join("\n"), sources, onSource)}</p>);
  }
  return <div className="answer-markdown">{blocks}</div>;
}
