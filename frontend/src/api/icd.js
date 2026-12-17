import request from './request'

export const getIcdCategories = () => request.get('/icd/categories')

export const getIcdDiseases = (params) => request.get('/icd/diseases', { params })

export const createIcdDisease = (data) => request.post('/icd/diseases', data)

export const updateIcdDisease = (id, data) => request.put(`/icd/diseases/${id}`, data)

export const deleteIcdDisease = (id) => request.delete(`/icd/diseases/${id}`)
