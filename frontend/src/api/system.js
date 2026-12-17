import request from './request'

/* 科室 */
export const getDepts = (params) => request.get('/system/depts', { params })
export const createDept = (data) => request.post('/system/depts', data)
export const updateDept = (id, data) => request.put(`/system/depts/${id}`, data)
export const deleteDept = (id) => request.delete(`/system/depts/${id}`)

/* 用户（人员管理） */
export const getUsers = (params) => request.get('/system/users', { params })
export const createUser = (data) => request.post('/system/users', data)
export const updateUser = (id, data) => request.put(`/system/users/${id}`, data)
export const deleteUser = (id) => request.delete(`/system/users/${id}`)
export const setUserStatus = (id, status) =>
  request.patch(`/system/users/${id}/status`, null, { params: { status } })

/* 角色 */
export const getRoles = () => request.get('/system/roles')
export const createRole = (data) => request.post('/system/roles', data)
export const updateRole = (id, data) => request.put(`/system/roles/${id}`, data)
export const deleteRole = (id) => request.delete(`/system/roles/${id}`)

/* 操作日志 */
export const getOpLogs = (params) => request.get('/system/op-logs', { params })
