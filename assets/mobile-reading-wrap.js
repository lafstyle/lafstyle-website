/* Mobile-only editorial phrase boundaries. No canvas, animation, text, URLs or event changes. */
(() => {
  const copy = document.querySelector('#top .hero .copy');
  const mq = matchMedia('(max-width:760px)');
  const phrases = [
    ['事業の可能性を','超えていく。'],
    ['同じ目線で考え、','戦略を描き、','実行する。'],
    ['事業の成長を支える','マーケティングパートナー。'],
    ['本質的な価値を見極め、','伝え方を磨く。'],
    ['人の心を動かす','企画とクリエイティブ。','広告・SNS・Webを通じて、','価値を届け、','成果につなげる','マーケティングを実現します。'],
    ['実行する力を、','企業の中にも。'],
    ['プロジェクトの','ディレクションから','企業研修、人材育成、','マーケティングの内製化まで。','継続的に成果を生み出せる','組織づくりを支援します。'],
    ['もっと身近に、','もっと頼れる','マーケティングを。'],
    ['外部の専門家でありながら、','社内のような距離感で。','企業ごとの課題や目標を共有し、','必要なマーケティング支援を','提供します。'],
    ['最大年間','広告運用額'],
    ['SNS経由での','売上増加'],
    ['まずは無料で','相談する'],
    ['サービスを','見る'],
    ['支援実績を見る'],
    ['組織支援について']
  ];
  const lookup = new Map(phrases.map(p => [p.join(''),p]));
  function makeParts(parts){
    const frag=document.createDocumentFragment();
    for (const part of parts){
      const span=document.createElement('span');
      span.className='lafs-phrase';span.textContent=part;frag.append(span);
    }
    return frag;
  }
  const editorial = [
    ['施策を増やす前に、','事業の進む','方向を整える。'],
    ['フォロワーの','先にある、','事業の成果へ。'],
    ['知ってもらう','だけでなく、','応募につなげる。'],
    ['学んで終わらない。','社内で','実践できる力を','育てる。'],
    ['見てもらった','その先に、','問い合わせに','つながる仕組みを。'],
    ['広告費を、','事業の成果に','つなげる。'],
    ['それぞれの強みを','つなぎ、','顧客の事業を','前に進める。'],
    ['デジタル社会の','進展と経営戦略']
  ];
  const editorialMap=new Map(editorial.map(p=>[p.join(''),p]));
  function updateEditorial(){
    const nodes=document.querySelectorAll('.hero-copy h1,.lafs-unified-cover strong,.journal-fallback strong,.cover strong');
    for(const node of nodes){
      if(!mq.matches){
        for(const part of node.querySelectorAll('.lafs-reading-phrase'))part.replaceWith(document.createTextNode(part.textContent));
        node.normalize();continue;
      }
      if(node.childElementCount)continue;
      const parts=editorialMap.get(node.textContent);
      if(!parts)continue;
      const frag=document.createDocumentFragment();
      for(const part of parts){
        const span=document.createElement('span');span.className='lafs-reading-phrase';span.textContent=part;frag.append(span);
      }
      node.replaceChildren(frag);
    }
  }
  function update(){
    updateEditorial();
    if(!copy)return;
    if (!mq.matches){
      for (const node of copy.querySelectorAll('.lafs-cta-label,.lafs-phrase')){
        if(node.isConnected)node.replaceWith(document.createTextNode(node.textContent));
      }
      for (const node of copy.querySelectorAll('h1 em,h2,p,.metric small,.cta'))node.normalize();
      return;
    }
    for (const node of copy.querySelectorAll('h1 em,h2,p,.metric small')){
      const parts=lookup.get(node.textContent);
      if(parts&&!node.querySelector('.lafs-phrase'))node.replaceChildren(makeParts(parts));
    }
    for(const cta of copy.querySelectorAll('.cta')){
      if(cta.querySelector('.lafs-cta-label'))continue;
      const node=[...cta.childNodes].find(n=>n.nodeType===Node.TEXT_NODE&&n.textContent.trim());
      if(!node)continue;
      const raw=node.textContent, parts=lookup.get(raw.trim());
      if(!parts)continue;
      const label=document.createElement('span');
      label.className='lafs-cta-label';
      label.append(document.createTextNode(raw.match(/^\s*/)[0]),makeParts(parts),document.createTextNode(raw.match(/\s*$/)[0]));
      node.replaceWith(label);
    }
  }
  update();
  if(copy)new MutationObserver(update).observe(copy,{childList:true});
  mq.addEventListener('change',update);
})();
