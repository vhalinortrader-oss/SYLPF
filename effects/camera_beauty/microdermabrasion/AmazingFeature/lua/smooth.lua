
--@input float curTime = 0.0{"widget":"slider","min":0,"max":3.0}
local exports = exports or {}
local smooth = smooth or {}
smooth.__index = smooth
function smooth.new(construct, ...)
    local self = setmetatable({}, smooth)
    if construct and smooth.constructor then smooth.constructor(self, ...) end
    self.startTime = 0.0
    self.endTime = 3.0
    self.curTime = 0.0
    self.first = nil
    self.intensity = 1.0
    self.hasFaceFlag = 1.0
    
    return self
end

function smooth:constructor()
end

function smooth:onUpdate(comp, detalTime)

    self:seekToTime(comp, self.curTime - self.startTime)
    

end

function smooth:start(comp)
    self.showSmooth = comp.entity.scene:findEntityBy("Group2")
    self.hsvMaterial = comp.entity.scene:findEntityBy("hsv"):getComponent("MeshRenderer").material
    self.blur1Material = comp.entity.scene:findEntityBy("blur1"):getComponent("MeshRenderer").material
    self.blur2Material = comp.entity.scene:findEntityBy("blur2"):getComponent("MeshRenderer").material

    self.blend2Material = comp.entity.scene:findEntityBy("blend2"):getComponent("MeshRenderer").material
    self.blur3Material = comp.entity.scene:findEntityBy("blur3"):getComponent("MeshRenderer").material
    self.blur4Material = comp.entity.scene:findEntityBy("blur4"):getComponent("MeshRenderer").material
end

function smooth:seekToTime(comp, time)
    if self.first == nil then
        self.first = true
        self:start(comp)
    end
    local result = Amaz.Algorithm.getAEAlgorithmResult()
    local faceCount = result:getFaceCount()
    if faceCount > 0 then

        self.blend2Material:setFloat("smoothIntensity",self.intensity)
    else
        self.hsvMaterial:setFloat("hasFaceFlag",self.hasFaceFlag)
        self.blend2Material:setFloat("smoothIntensity",self.intensity)
    end 

    self.blur1Material:setFloat("texBlurWidthOffset",1.0/324.0)
    self.blur1Material:setFloat("texBlurHeightOffset",0.0)
    self.blur2Material:setFloat("texBlurWidthOffset",0.0)
    self.blur2Material:setFloat("texBlurHeightOffset",1.0/576.0)

    self.blur3Material:setFloat("widthOffset",1.0/324.0)
    self.blur3Material:setFloat("heightOffset",1.0/576.0)
    self.blur3Material:setFloat("value_factor",50.0)

    self.blur4Material:setFloat("widthOffset",1.0/324.0)
    self.blur4Material:setFloat("heightOffset",1.0/576.0)
    self.blur4Material:setFloat("value_factor",25.0)

end

function smooth:onEvent(sys,event)
    if event.type == Amaz.AppEventType.SetEffectIntensity then
        if event.args:get(0) == "intensity" then
            self.intensity = event.args:get(1)
        end   
    end
  
end

exports.smooth = smooth
return exports