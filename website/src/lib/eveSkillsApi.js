import { apiRequest } from './request'

const BASE_PATH = '/eve/skills'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'Skills are unavailable right now.',
    missingTokenMessage: 'Sign in to use skills.',
    ...options,
  })
}

function change(path, method, body) {
  return request(path, { method, invalidate: [BASE_PATH], ...(body && { body: JSON.stringify(body) }) })
}

export async function loadEveSkills() {
  return (await request('', { useCache: false })).skills
}

/** Creates a skill, or updates it when `id` is given. */
export function saveEveSkill({ id, name, command, description, instructions }) {
  return change(id ? `/${encodeURIComponent(id)}` : '', id ? 'PATCH' : 'POST', { name, command, description, instructions })
}

export function setEveSkillEnabled(skillId, enabled) {
  return change(`/${encodeURIComponent(skillId)}`, 'PATCH', { enabled })
}

export function deleteEveSkill(skillId) {
  return change(`/${encodeURIComponent(skillId)}`, 'DELETE')
}

export function installEveSkill({ content, url, filename, command }) {
  return change('/install', 'POST', {
    ...(content ? { content } : {}),
    ...(url ? { url } : {}),
    ...(filename ? { filename } : {}),
    ...(command ? { command } : {}),
  })
}
