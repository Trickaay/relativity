// Generated from orion.ir. JS Number widens f32 arithmetic for long integrations.
function attraction(s0,s1){
 const s2=dot(s0,s0)
 return scale(s0,(s1/(s2*Math.sqrt(s2))))
}
function differential(s3,s4,s5){
 return sub(attraction(sub(s4,s3),s5),attraction(s4,s5))
}
function orion_force(s6,s7,s8,s9){
 const s10=attraction(s6,(-s9[0]))
 const s11=differential(s6,s7,s9[1])
 const s12=differential(s6,s8,s9[2])
 return add(add(s10,s11),s12)
}
