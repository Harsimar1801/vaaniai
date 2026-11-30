import type { ConnectionProvider } from './connections'
export type Access = {room:string;role:'caller'|'receiver';key:string}

export class VoicePeer implements ConnectionProvider<Access> {
  method = 'webrtc' as const
  private ws?:WebSocket
  private pc?:RTCPeerConnection
  private stream?:MediaStream
  private queued:RTCIceCandidateInit[]=[]
  private timer?:ReturnType<typeof setTimeout>
  private closed=false
  constructor(private audio:HTMLAudioElement,private status:(state:string)=>void){}
  private send(type:string,data={}){if(this.ws?.readyState===WebSocket.OPEN)this.ws.send(JSON.stringify({type,...data}))}
  private deadline(ms:number){clearTimeout(this.timer);this.timer=setTimeout(()=>this.close('timeout'),ms)}
  async connect(access:Access){
    const url=new URL('/ws/transfer',location.href)
    url.protocol=location.protocol==='https:'?'wss:':'ws:'
    const ws=this.ws=new WebSocket(url)
    this.deadline(65000)
    ws.onopen=()=>ws.send(JSON.stringify(access))
    ws.onclose=e=>this.close(e.code===1008?'unauthorized':'disconnected')
    ws.onerror=()=>this.close('failed')
    let queue=Promise.resolve()
    ws.onmessage=e=>{
      const m=JSON.parse(e.data)
      if(['timeout','rejected','busy','disconnected','failed'].includes(m.type)){this.close(m.type);return}
      queue=queue.then(async()=>{
        if(this.closed)return
        if(m.type==='waiting'||m.type==='incoming'){this.status(m.type);return}
        if(m.type==='accepted'){
          this.status('accepted'); this.deadline(30000)
          const pc=await this.microphone()
          const offer=await pc.createOffer()
          await pc.setLocalDescription(offer)
          this.send('offer',{sdp:offer.sdp});return
        }
        const pc=this.pc
        if(!pc)throw Error()
        if(m.type==='ice'){
          if(pc.remoteDescription)await pc.addIceCandidate(m.candidate)
          else this.queued.push(m.candidate)
        }else if(m.type==='offer'||m.type==='answer'){
          await pc.setRemoteDescription({type:m.type,sdp:m.sdp})
          for(const c of this.queued.splice(0))await pc.addIceCandidate(c)
          if(m.type==='offer'){
            const answer=await pc.createAnswer()
            await pc.setLocalDescription(answer)
            this.send('answer',{sdp:answer.sdp})
          }
        }
      }).catch(()=>this.close('failed'))
    }
  }
  private async microphone(){
    const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true},video:false})
    if(this.closed){stream.getTracks().forEach(t=>t.stop());throw Error()}
    this.stream=stream
    const pc=this.pc=new RTCPeerConnection({iceServers:[]})
    for(const track of stream.getAudioTracks())pc.addTrack(track,stream)
    pc.ontrack=e=>{this.audio.srcObject=e.streams[0];void this.audio.play().catch(()=>{})}
    pc.onicecandidate=e=>{if(e.candidate)this.send('ice',{candidate:e.candidate.toJSON()})}
    pc.onconnectionstatechange=()=>{
      if(pc.connectionState==='connected'){clearTimeout(this.timer);this.status('connected')}
      if(pc.connectionState==='disconnected'||pc.connectionState==='failed')this.close(pc.connectionState)
    }
    return pc
  }
  async accept(){this.status('accepting');this.deadline(30000)
    try{await this.microphone();this.send('accept');this.status('accepted')}catch{this.close('failed')}}
  reject(){this.send('reject');this.close('rejected')}
  close(state='disconnected'){
    if(this.closed)return
    this.closed=true;clearTimeout(this.timer)
    this.send(state==='failed'?'failed':'disconnect')
    this.ws?.close();this.pc?.close();this.stream?.getTracks().forEach(t=>t.stop())
    this.audio.srcObject=null;this.status(state)
  }
}
