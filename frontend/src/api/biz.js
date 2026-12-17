import request from './request'

// 体检业务 API（P1：人员 / 登记 / 收费 / 分诊检查 / 报告）
export const personApi = {
  list: (params) => request.get('/biz/persons', { params }),
  get: (id) => request.get(`/biz/persons/${id}`),
  create: (data) => request.post('/biz/persons', data),
  update: (id, data) => request.put(`/biz/persons/${id}`, data),
  remove: (id) => request.delete(`/biz/persons/${id}`),
}

export const regApi = {
  list: (params) => request.get('/biz/registrations', { params }),
  get: (id) => request.get(`/biz/registrations/${id}`),
  create: (data) => request.post('/biz/registrations', data),
  update: (id, data) => request.put(`/biz/registrations/${id}`, data),
  remove: (id) => request.delete(`/biz/registrations/${id}`),
  charge: (id, data) => request.post(`/biz/registrations/${id}/charge`, data),
  assign: (id) => request.post(`/biz/registrations/${id}/assign`),
  audit: (id, data) => request.post(`/biz/registrations/${id}/audit`, data),
  issueReport: (id) => request.post(`/biz/registrations/${id}/report`),
}

export const chargeApi = {
  list: (params) => request.get('/biz/charges', { params }),
  get: (id) => request.get(`/biz/charges/${id}`),
  refund: (id, data) => request.post(`/biz/charges/${id}/refund`, data),
}

export const examApi = {
  orders: (params) => request.get('/biz/exam-orders', { params }),
  results: (params) => request.get('/biz/exam-results', { params }),
  batchResults: (data) => request.post('/biz/exam-results/batch', data),
  summaries: (params) => request.get('/biz/exam-summaries', { params }),
  saveSummary: (data) => request.post('/biz/exam-summaries', data),
}

export const reportApi = {
  list: (params) => request.get('/biz/reports', { params }),
  get: (id) => request.get(`/biz/reports/${id}`),
  print: (id) => request.post(`/biz/reports/${id}/print`),
}

export const medicalApi = {
  list: (params) => request.get('/biz/medical-records', { params }),
  create: (data) => request.post('/biz/medical-records', data),
  update: (id, data) => request.put(`/biz/medical-records/${id}`, data),
  remove: (id) => request.delete(`/biz/medical-records/${id}`),
}

export const importApi = {
  downloadTemplate: () => request.get('/biz/import/registration-template', { responseType: 'blob' }),
  upload: (formData) =>
    request.post('/biz/import/registrations', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    }),
}

export const certApi = {
  candidates: (params) => request.get('/biz/cert-candidates', { params }),
  issue: (data) => request.post('/biz/cert-issue', data),
  issueBatch: (data) => request.post('/biz/cert-issue/batch', data),
  records: (params) => request.get('/biz/cert-records', { params }),
  markPrint: (id) => request.post(`/biz/cert-records/${id}/print`),
}

export const blacklistApi = {
  list: (params) => request.get('/biz/blacklist', { params }),
  summary: () => request.get('/biz/blacklist/summary'),
  get: (id) => request.get(`/biz/blacklist/${id}`),
  create: (data) => request.post('/biz/blacklist', data),
  update: (id, data) => request.put(`/biz/blacklist/${id}`, data),
  release: (id, data) => request.post(`/biz/blacklist/${id}/release`, data),
  remove: (id) => request.delete(`/biz/blacklist/${id}`),
}

export const printApi = {
  barcode: (text, code = 'code128') =>
    request.get('/biz/barcode', { params: { text, code }, responseType: 'blob' }),
}
