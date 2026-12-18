import type { Project } from '../../api'

/** The model the simulation uses, without its disabled parts (the server's components.active). */
export function activeParts(project: Project): Project {
  const off = new Set(project.components.filter((part) => part.disabled).map((part) => part.id))
  if (!off.size) return project
  return {
    ...project,
    components: project.components.filter((part) => !off.has(part.id)),
    faces: project.faces.filter((face) => !off.has(face.component)),
    edges: project.edges.filter((edge) => !off.has(edge.component)),
  }
}
