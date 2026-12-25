export const SKILL_MENU_ID = 'eve-skill-menu'

/** The skills that fit what is typed after a slash. The message field keeps the focus. */
export function EveSkillMenu({ skills, activeIndex, onChoose }) {
  return (
    <ul className="eve-skill-menu" id={SKILL_MENU_ID} role="listbox" aria-label="Skills">
      {skills.map((skill, index) => (
        <li
          key={skill.id}
          id={`${SKILL_MENU_ID}-${index}`}
          role="option"
          aria-selected={index === activeIndex}
          ref={index === activeIndex ? (element) => element?.scrollIntoView({ block: 'nearest' }) : undefined}
          onMouseDown={(event) => {
            event.preventDefault()
            onChoose(skill)
          }}
        >
          <strong>{skill.name}</strong>
          <code>/{skill.command}</code>
          <span>{skill.description}</span>
        </li>
      ))}
      {!skills.length && <li className="eve-skill-menu-empty" role="option" aria-selected="false" aria-disabled="true">No skill with this name. Create one in the Skills tab.</li>}
    </ul>
  )
}
