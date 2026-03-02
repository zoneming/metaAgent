import React from "react";

type MarkdownComponent = React.ComponentType<Record<string, unknown>>;

type MarkdownComponents = {
  a?: MarkdownComponent;
  code?: MarkdownComponent;
};

type ReactMarkdownProps = {
  children: string;
  components?: MarkdownComponents;
  remarkPlugins?: unknown[];
};

function renderInline(text: string, components?: MarkdownComponents): React.ReactNode[] {
  const parts = text.split(/(\[[^\]]+\]\(https?:\/\/[^)\s]+\)|\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={`strong-${index}`}>{part.slice(2, -2)}</strong>;
    }

    const linkMatch = /^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/.exec(part);
    if (linkMatch) {
      const linkText = linkMatch[1];
      const linkHref = linkMatch[2];
      const Anchor = components?.a;
      if (Anchor) {
        return (
          <Anchor key={`link-${index}`} href={linkHref}>
            {linkText}
          </Anchor>
        );
      }
      return (
        <a key={`link-${index}`} href={linkHref}>
          {linkText}
        </a>
      );
    }

    return <React.Fragment key={`text-${index}`}>{part}</React.Fragment>;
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

export default function ReactMarkdown({
  children,
  components,
}: ReactMarkdownProps): React.JSX.Element {
  const lines = children.split(/\r?\n/);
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
      const Code = components?.code;
      if (Code) {
        blocks.push(<Code key={`code-${blocks.length}`}>{codeLines.join("\n")}</Code>);
      } else {
        blocks.push(
          <pre key={`code-${blocks.length}`}>
            <code>{codeLines.join("\n")}</code>
          </pre>
        );
      }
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
        const tableElement = (
          <table>
            <thead>
              <tr>
                {header.map((cell, cellIndex) => (
                  <th key={`th-${cellIndex}`}>{renderInline(cell, components)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={`tr-${rowIndex}`}>
                  {row.map((cell, cellIndex) => (
                    <td key={`td-${rowIndex}-${cellIndex}`}>{renderInline(cell, components)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        );
        blocks.push(React.cloneElement(tableElement, { key: `table-${blocks.length}` }));
        continue;
      }
    }

    const headingMatch = /^(#{1,6})\s+(.+)$/.exec(line);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const text = headingMatch[2];
      const HeadingTag = `h${level}` as keyof React.JSX.IntrinsicElements;
      blocks.push(<HeadingTag key={`h-${blocks.length}`}>{renderInline(text, components)}</HeadingTag>);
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
            <li key={`li-${itemIndex}`}>{renderInline(item, components)}</li>
          ))}
        </ul>
      );
      continue;
    }

    blocks.push(<p key={`p-${blocks.length}`}>{renderInline(line, components)}</p>);
    index += 1;
  }

  return <>{blocks}</>;
}
