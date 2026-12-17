import request from './request'

export const getDictTypes = () => request.get('/dict/types')

export const getDictItems = (params) => request.get('/dict/items', { params })

export const createDictItem = (data) => request.post('/dict/items', data)

export const updateDictItem = (id, data) => request.put(`/dict/items/${id}`, data)

export const deleteDictItem = (id) => request.delete(`/dict/items/${id}`)

export const toggleDictDisabled = (id, disabled) =>
  request.patch(`/dict/items/${id}/disabled`, null, { params: { disabled } })
