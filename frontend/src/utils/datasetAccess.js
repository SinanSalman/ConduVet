export const setScope = all => all ? ['ALL'] : []

export function accessPreview(original, selected, registered, search) {
  const options = [...new Set([...registered, ...original])].filter(g => g !== 'ALL')
  const before = original.includes('ALL') ? registered : original
  return {
    visible: options.filter(g => g.toUpperCase().includes(search.trim().toUpperCase())),
    dropsUnnamed: original.includes('ALL') && !selected.includes('ALL'),
    valid: selected.length > 0,
    lost: selected.includes('ALL') ? [] : before.filter(g => !selected.includes(g)),
  }
}
