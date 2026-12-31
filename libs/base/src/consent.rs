//! Each incoming transport owns one prompt. A reconnect starts from scratch.
#[derive(Default)]
pub enum Consent {
    #[default]
    New,
    Pending,
    Approved,
}

impl Consent {
    pub fn request(&mut self) -> bool {
        if !matches!(self, Self::New) {
            return false;
        }
        *self = Self::Pending;
        true
    }

    pub fn local_accept(&mut self) -> bool {
        if !matches!(self, Self::Pending) {
            return false;
        }
        *self = Self::Approved;
        true
    }

    pub fn permits(&self, encrypted: bool) -> bool {
        encrypted && matches!(self, Self::Approved)
    }
}

pub fn verified_peer(encrypted: bool, signed_identity: bool) -> bool {
    encrypted && signed_identity
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn local_click_requires_a_pending_request_and_encryption() {
        let mut c = Consent::default();
        assert!(!c.local_accept());
        assert!(!c.permits(true));
        assert!(c.request());
        assert!(!c.permits(true));
        assert!(!c.request());
        assert!(c.local_accept());
        assert!(!c.local_accept());
        assert!(!c.permits(false));
        assert!(c.permits(true));
        assert!(!Consent::default().permits(true));
    }

    #[test]
    fn reject_downgrade_and_unsigned_peer() {
        assert!(!verified_peer(false, false));
        assert!(!verified_peer(false, true));
        assert!(!verified_peer(true, false));
        assert!(verified_peer(true, true));
    }

    #[tokio::test]
    async fn encrypted_loopback_requires_approval_and_rejects_raw_mode() {
        use hbb_common::{sodiumoxide, Stream};
        use tokio::net::{TcpListener, TcpStream};

        sodiumoxide::init().unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let addr = listener.local_addr().unwrap();
        let mut peer = Stream::from(TcpStream::connect(addr).await.unwrap(), addr);
        let (socket, remote) = listener.accept().await.unwrap();
        let mut host = Stream::from(socket, remote);
        let mut consent = Consent::default();
        assert!(!verified_peer(peer.is_secured(), true));
        let key = sodiumoxide::crypto::secretbox::gen_key();
        host.set_key(key.clone());
        peer.set_key(key);
        assert!(consent.request());
        assert!(!consent.permits(host.is_secured()));
        assert!(consent.local_accept());
        assert!(consent.permits(host.is_secured()));
        peer.send_raw(b"QosTereze".to_vec()).await.unwrap();
        let received = host.next_timeout(2000).await.unwrap().unwrap();
        assert_eq!(&received[..], b"QosTereze");
        host.set_raw();
        assert!(!consent.permits(host.is_secured()));
    }
}
