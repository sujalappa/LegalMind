import React from 'react'

interface MarkdownRendererProps {
  content: string
}

function renderInline(text: string): React.ReactNode[] {
  // Matches **bold** and `inline code`
  const parts = text.split(/(\*\*.*?\*\*|`.*?`)/g)
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={index}>{part.slice(2, -2)}</strong>
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code key={index} className="inline-code">
          {part.slice(1, -1)}
        </code>
      )
    }
    return part
  })
}

export default function MarkdownRenderer({ content }: MarkdownRendererProps) {
  if (!content) return null

  const lines = content.split('\n')
  const elements: React.ReactNode[] = []
  let currentTable: string[][] = []
  let inTable = false
  let keyCounter = 0

  const flushTable = () => {
    if (currentTable.length > 0) {
      const header = currentTable[0]
      // Skip the separator row (e.g. |---|---|) if present
      const hasSeparator = currentTable.length > 1 && currentTable[1].every((cell) => cell.trim().startsWith('-') || cell.trim().includes(':'))
      const rows = hasSeparator ? currentTable.slice(2) : currentTable.slice(1)

      elements.push(
        <div key={`table-wrapper-${keyCounter++}`} className="markdown-table-wrapper">
          <table className="markdown-table">
            <thead>
              <tr>
                {header.map((cell, i) => (
                  <th key={i}>{renderInline(cell.trim())}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {row.map((cell, cellIndex) => (
                    <td key={cellIndex}>{renderInline(cell.trim())}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )
      currentTable = []
    }
    inTable = false
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const isRow = line.trim().startsWith('|') && line.trim().endsWith('|')

    if (isRow) {
      inTable = true
      // Extract cell contents between pipe characters
      const cells = line
        .split('|')
        .slice(1, -1)
      currentTable.push(cells)
    } else {
      if (inTable) {
        flushTable()
      }

      const trimmed = line.trim()
      if (trimmed.startsWith('* ') || trimmed.startsWith('- ')) {
        elements.push(
          <li key={`li-${keyCounter++}`} className="markdown-list-item">
            {renderInline(trimmed.slice(2))}
          </li>
        )
      } else if (trimmed.startsWith('#')) {
        // Headers
        const level = trimmed.match(/^#+/)?.[0].length || 1
        const headerText = trimmed.replace(/^#+\s*/, '')
        const headingKey = `h-${keyCounter++}`
        
        if (level === 1) {
          elements.push(
            <h2 key={headingKey} className="markdown-header markdown-h1">
              {renderInline(headerText)}
            </h2>
          )
        } else if (level === 2) {
          elements.push(
            <h3 key={headingKey} className="markdown-header markdown-h2">
              {renderInline(headerText)}
            </h3>
          )
        } else if (level === 3) {
          elements.push(
            <h4 key={headingKey} className="markdown-header markdown-h3">
              {renderInline(headerText)}
            </h4>
          )
        } else {
          elements.push(
            <h5 key={headingKey} className="markdown-header markdown-h4">
              {renderInline(headerText)}
            </h5>
          )
        }
      } else if (trimmed) {
        elements.push(
          <p key={`p-${keyCounter++}`} className="markdown-paragraph">
            {renderInline(line)}
          </p>
        )
      }
    }
  }

  if (inTable) {
    flushTable()
  }

  return <div className="markdown-content">{elements}</div>
}
