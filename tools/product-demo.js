/* Original, deterministic product/order demonstrations. No simulated garment footage. */
window.renderProductDemo = function(sc, time) {
  const stage=document.getElementById('demoStage');
  if(!sc.demoType){stage.style.display='none';return;}
  stage.style.display='block';
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const u=Math.max(0,Math.min(.999,time/Math.max(.1,sc.dur)));
  const phase=Math.floor(u*3), local=(u*3)%1, ease=1-Math.pow(1-local,3);
  const text=(x,y,s,size=32,color='#102331',anchor='start')=>`<text x="${x}" y="${y}" fill="${color}" font-size="${size}" text-anchor="${anchor}" font-family="BVP,sans-serif">${esc(s)}</text>`;
  let art='';
  if(sc.demoType==='order_flow'){
    art+=text(120,205,'MỘT DANH SÁCH, KIỂM TỪNG NGƯỜI',31);
    ['THÀNH VIÊN','TÊN / SỐ / SIZE','ĐỐI CHIẾU'].forEach((s,i)=>art+=text([120,430,760][i],290,s,25,'#607981'));
    for(let i=0;i<3;i++){
      const done=i<phase || (i===phase && ease>.7), y=390+i*140;
      art+=`<path d="M120 ${y+45}H930" stroke="#ccdedd" stroke-width="2"/>`;
      art+=text(120,y,`ĐỘI VIÊN ${i+1}`,30)+text(430,y,done?'Đã đối chiếu':'Cần kiểm tra',30,done?'#087f83':'#607981');
      art+=`<circle cx="825" cy="${y-12}" r="29" fill="${done?'#087f83':'#dcebea'}"/>`;
      if(done)art+=`<path d="M809 ${y-12}l10 10 22-24" stroke="white" stroke-width="5" fill="none"/>`;
    }
  }else{
    art+=`<path d="M380 220L290 260L190 410L300 485L355 420V760H725V420L780 485L890 410L790 260L700 220C650 300 430 300 380 220Z" fill="#dcebea" stroke="#087f83" stroke-width="5"/>`;
    if(sc.demoType==='size_check'){
      const width=phase>0?1:ease, height=phase>1?1:(phase===1?ease:0);
      art+=`<path d="M380 410H${380+320*width}" stroke="#d75138" stroke-width="7"/><path d="M540 320V${320+410*height}" stroke="#d75138" stroke-width="7"/>`;
      art+=text(540,190,'ĐỐI CHIẾU SỐ ĐO',39,'#102331','middle');
      art+=text(540,850,phase===0?'Chiều ngang áo':phase===1?'Chiều dài áo':'So với bảng size đã xác nhận',32,'#087f83','middle');
    }else if(sc.demoType==='print_proof'){
      art+=text(540,190,'DUYỆT TRƯỚC KHI IN',39,'#102331','middle');
      art+=text(540,420,'TÊN BẠN',47,'#102331','middle');
      if(phase>=1)art+=text(540,615,'10',150,'#087f83','middle');
      if(phase===2)art+=`<rect x="390" y="340" width="300" height="340" rx="14" fill="none" stroke="#d75138" stroke-width="5" stroke-dasharray="12 8"/>`;
      art+=text(540,850,'Tên và số trên hình chỉ là ví dụ',29,'#607981','middle');
    }
  }
  art+=text(540,970,sc.demoSteps[phase],31,'#102331','middle');
  stage.innerHTML=`<svg width="1080" height="1130" viewBox="0 0 1080 1130"><rect x="70" y="90" width="940" height="970" rx="24" fill="#f7faf9"/>${text(120,145,'HOẠT HỌA HƯỚNG DẪN • MINH HỌA',24,'#607981')}${art}</svg>`;
};
