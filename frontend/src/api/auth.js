import request from './request'

// 认证相关接口（响应拦截器已解包 code===0 的 data.data）
export const login = (data, config = {}) => request.post('/auth/login', data, config)
export const logout = () => request.post('/auth/logout')
export const getProfile = () => request.get('/auth/profile')
export const getMenus = () => request.get('/auth/menus')
