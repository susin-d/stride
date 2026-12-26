// Store IDs rather than copies of navigation entries so new destinations appear automatically.
const required = new Set(['dashboard', 'setting'])

export function sidebarGroups(items, preferences) {
  const order = Array.isArray(preferences?.order) ? preferences.order : []
  const hidden = new Set(Array.isArray(preferences?.hidden) ? preferences.hidden : [])
  const ids = [...new Set([...order, ...items.map(item => item.id)])]
  const byId = new Map(items.map(item => [item.id, item]))
  const ordered = ids.map(id => byId.get(id)).filter(Boolean)
  return [...new Set(items.map(item => item.group))].map(group => ({
    group,
    items: ordered.filter(item => item.group === group).map(item => ({
      ...item, required: required.has(item.id), hidden: !required.has(item.id) && hidden.has(item.id),
    })),
  }))
}

export function moveItem(groups, group, index, offset) {
  return groups.flatMap(section => {
    const ids = section.items.map(item => item.id)
    const next = index + offset
    if (section.group === group && index >= 0 && index < ids.length && next >= 0 && next < ids.length) {
      ;[ids[index], ids[next]] = [ids[next], ids[index]]
    }
    return ids
  })
}
