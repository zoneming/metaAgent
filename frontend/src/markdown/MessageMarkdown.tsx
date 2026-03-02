import React from "react";

type MessageMarkdownProps = {
  content: string;
};

function renderInline(text: string): React.ReactNode[] {
  const chunks = text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean);
  return chunks.map((chunk, index) => {
    if (chunk.startsWith("**") && chunk.endsWith("**")) {
      return <strong key={`strong-${index}`}>{chunk.slice(2, -2)}</strong>;
    }
    return <React.Fragment key={`text-${index}`}>{chunk}</React.Fragment>;
  });
}

function parseTableRow(line: string): string[] {
  return line
    .slice(1, -1)
    .split("|")
    .map((cell) => cell.trim());
}

function isTableSeparator(line: string): boolean {
  const cells = parseTableRow(line);
  return cells.every((cell) => /^:?-{3,}:?$/.test(cell));
}

export function MessageMarkdown({ content }: MessageMarkdownProps): React.JSX.Element {
  const lines = content.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index] ?? "";

    if (!line.trim()) {
      index += 1;
      continue;
    }

    if (line.startsWith("```")) {
      const codeLines: string[] = [];
      index += 1;
      while (index < lines.length && !(lines[index] ?? "").startsWith("```")) {
        codeLines.push(lines[index] ?? "");
        index += 1;
      }
      if (index < lines.length) {
        index += 1;
      }
      blocks.push(
        <pre key={`code-${blocks.length}`}>
          <code>{codeLines.join("\n")}</code>
        </pre>
      );
      continue;
    }

    if (line.startsWith("|") && index + 2 < lines.length && (lines[index + 1] ?? "").startsWith("|")) {
      const header = parseTableRow(line);
      const separator = lines[index + 1] ?? "";
      if (separator.startsWith("|") && isTableSeparator(separator)) {
        index += 2;
        const rows: string[][] = [];
        while (index < lines.length && (lines[index] ?? "").startsWith("|")) {
          rows.push(parseTableRow(lines[index] ?? ""));
          index += 1;
        }
        blocks.push(
          <table key={`table-${blocks.length}`}>
            <thead>
              <tr>
                {header.map((cell, cellIndex) => (
                  <th key={`th-${cellIndex}`}>{renderInline(cell)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={`tr-${rowIndex}`}>
                  {row.map((cell, cellIndex) => (
                    <td key={`td-${rowIndex}-${cellIndex}`}>{renderInline(cell)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        );
        continue;
      }
    }

    const headingMatch = /^(#{1,6})\s+(.+)$/.exec(line);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const text = headingMatch[2];
      const HeadingTag = `h${level}` as keyof React.JSX.IntrinsicElements;
      blocks.push(<HeadingTag key={`h-${blocks.length}`}>{renderInline(text)}</HeadingTag>);
      index += 1;
      continue;
    }

    if (/^-\s+/.test(line)) {
      const items: string[] = [];
      while (index < lines.length && /^-\s+/.test(lines[index] ?? "")) {
        items.push((lines[index] ?? "").replace(/^-\s+/, ""));
        index += 1;
      }
      blocks.push(
        <ul key={`ul-${blocks.length}`}>
          {items.map((item, itemIndex) => (
            <li key={`li-${itemIndex}`}>{renderInline(item)}</li>
          ))}
        </ul>
      );
      continue;
    }

    blocks.push(<p key={`p-${blocks.length}`}>{renderInline(line)}</p>);
    index += 1;
  }

  return <div>{blocks}</div>;
}
