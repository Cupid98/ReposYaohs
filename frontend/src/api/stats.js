import request from './request'

/**
 * 体检业务 · 查询统计（P2-1）
 * 后端 /api/biz/stats/* 只读聚合，统一筛选参数：
 * date_from / date_to / industry_code / region_code / job_code / exam_type / status
 */
export const statsApi = {
  overview: (params) => request.get('/biz/stats/overview', { params }),
  workload: (params) => request.get('/biz/stats/workload', { params }),
  arrival: (params) => request.get('/biz/stats/arrival', { params }),
}
