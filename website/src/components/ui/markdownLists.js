/** Reads Markdown lists, including lists inside lists. */

const LIST_LINE = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/

export function isListLine(line) {
  return LIST_LINE.test(line)
}

function newList(marker) {
  const ordered = /\d/.test(marker)
  return { ordered, start: ordered ? Number.parseInt(marker, 10) : 1, items: [] }
}

/** The list that starts at `index`, and the line after it. */
export function readList(lines, startIndex) {
  const [, firstIndent, firstMarker] = lines[startIndex].match(LIST_LINE)
  const list = newList(firstMarker)
  const indent = firstIndent.length
  let index = startIndex

  while (index < lines.length) {
    const line = lines[index]
    const match = line.match(LIST_LINE)
    if (match) {
      const [, itemIndent, marker, text] = match
      if (itemIndent.length < indent) break
      if (itemIndent.length > indent + 1) {
        const nested = readList(lines, index)
        list.items.at(-1).lists.push(nested.list)
        index = nested.nextIndex
        continue
      }
      if (/\d/.test(marker) !== list.ordered) break
      list.items.push({ text, lists: [] })
      index += 1
    } else if (!line.trim()) {
      // An empty line ends the list, unless another item follows it
      const next = lines[index + 1]?.match(LIST_LINE)
      if (!next || next[1].length < indent) break
      if (next[1].length <= indent + 1 && /\d/.test(next[2]) !== list.ordered) break
      index += 1
    } else if (/^\s{2,}\S/.test(line) && !/^\s*```/.test(line) && line.search(/\S/) > indent) {
      const item = list.items.at(-1)
      item.text = `${item.text} ${line.trim()}`
      index += 1
    } else {
      break
    }
  }
  return { list, nextIndex: index }
}
