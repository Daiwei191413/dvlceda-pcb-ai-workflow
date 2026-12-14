// 仅在嘉立创 EDA 专业版 invoke 的 async 函数体内运行。两个参数都必须匹配。
const cfg = __CLI__.args;
async function guard() {
  const project = await eda.dmt_Project.getCurrentProjectInfo();
  const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (!cfg?.project || !cfg?.uuid || project?.friendlyName !== cfg.project || doc?.uuid !== cfg.uuid)
    throw new Error("当前工程或 PCB UUID 与预期不一致");
  return doc.uuid;
}
const uuid = await guard();
const api = eda.pcb_PrimitiveComponent;
const cs = [];
for (const component of await api.getAll()) {
  const pins = await api.getAllPinsByPrimitiveId(component.getState_PrimitiveId());
  if (!Array.isArray(pins)) throw new Error("焊盘信息不可用");
  cs.push([component.getState_Designator(), component.getState_Layer(),
    pins.map(p => [p.padNumber, p.net, p.x, p.y, p.pad, p.hole])]);
}
if (cs.length === 0) throw new Error("目标 PCB 无器件");
await guard();
const drc = await eda.pcb_Drc.checkDetailed();
await guard();
return {uuid,cs,drc};
