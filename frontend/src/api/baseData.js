import request from './request'

/**
 * 基础数据通用 CRUD 工厂。
 * 后端 /api/base/<resource> 统一提供 分页列表 / 新增 / 修改 / 逻辑删除。
 */
export function createBaseApi(resource) {
  const base = `/base/${resource}`
  return {
    list: (params) => request.get(base, { params }),
    create: (data) => request.post(base, data),
    update: (id, data) => request.put(`${base}/${id}`, data),
    remove: (id) => request.delete(`${base}/${id}`),
  }
}

export const regionsApi = createBaseApi('regions')
export const industriesApi = createBaseApi('industries')
export const jobsApi = createBaseApi('jobs')
export const unitNaturesApi = createBaseApi('unit-natures')
export const certTypesApi = createBaseApi('cert-types')
export const trainingsApi = createBaseApi('trainings')
export const certNoRulesApi = createBaseApi('cert-no-rules')
export const packagesApi = createBaseApi('packages')
export const examItemsApi = createBaseApi('exam-items')
export const conclusionsApi = createBaseApi('conclusions')
export const opinionTemplatesApi = createBaseApi('opinion-templates')
export const templatesApi = createBaseApi('templates')
export const packageItemsApi = createBaseApi('package-items')
