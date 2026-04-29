import type { components } from './schema'

export type Project = components['schemas']['Project'] & { role: 'manager' | 'developer' | 'guest' }
export type ApiKey = components['schemas']['ApiKey']
export type EscaPointer = components['schemas']['EscaPointer']

export type User = components['schemas']['UserRead']
export type Member = components['schemas']['ProjectMemberRead']

export type StatsResponse = components['schemas']['StatsResponse']
export type HealthResponse = components['schemas']['HealthResponse']
