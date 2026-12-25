/** Choosing a skill by typing its command, such as "/weekly-report". */

const MAX_COMMAND_LENGTH = 40

/** Enabled skills for what is typed after the slash, or null when no command is being typed. */
export function matchingSkills(draft, skills) {
  const typed = draft.match(/^\/([\w-]*)$/)?.[1].toLowerCase()
  if (typed === undefined) return null
  const enabled = skills.filter((skill) => skill.enabled)
  const startsWith = enabled.filter((skill) => skill.command.startsWith(typed))
  const contains = enabled.filter((skill) => !startsWith.includes(skill)
    && (skill.command.includes(typed) || skill.name.toLowerCase().includes(typed)))
  return [...startsWith, ...contains]
}

/** Splits "/command text" when the command is a skill. */
export function readSkillCommand(text, skills) {
  const [, command, rest] = text.match(/^\/([\w-]+)(?:\s+([\s\S]*))?$/) ?? []
  const skill = command && skills.find((item) => item.enabled && item.command === command.toLowerCase())
  return skill ? { skill, text: rest ?? '' } : { skill: null, text }
}

/** A command made from a name: "Weekly Report!" becomes "weekly-report". */
export function commandFromName(name) {
  return name
    .normalize('NFKD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .slice(0, MAX_COMMAND_LENGTH)
    .replace(/^-|-$/g, '')
}
